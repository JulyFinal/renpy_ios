# 触屏输入替代品：iOS 上没有物理键盘，游戏里所有 `renpy.input(...)`
# （输激活码、输名字、筛选框）在 box 里体验很差或被键盘盖住。
#
# 这里把 `renpy.input` 换成一个自带屏幕键盘，行为与原生一致：
#   * 返回用户输入的字符串（点"确定"）
#   * 点"取消"或空串时返回 ""（和原生 renpy.input 语义一致）
#
# 只在 box 模式或 iOS 上生效，桌面调试完全不受影响。

init -880 python:

    import os as _ios_input_os

    _IOS_KEYPAD_ROWS = [
        list(u"ABCDEFGHIJ"),
        list(u"KLMNOPQRST"),
        list(u"UVWXYZ0123"),
        list(u"456789-_."),
    ]

    def _ios_key_add(ch, cur, limit, allow):
        if limit and len(cur) >= limit:
            return cur
        if allow and ch not in allow:
            return cur
        return cur + ch

    def _ios_key_del(cur):
        if not cur:
            return cur
        return cur[:-1]

    # 挑一个能显示中文的字体：box 里 base/game/fonts 一定有一份，
    # 找不到就退回 DejaVuSans（英文提示仍然清楚）。
    def _ios_input_font():
        for cand in (u"fonts/SourceHanSansLite.ttf",):
            try:
                if renpy.loader.loadable(cand):
                    return cand
            except Exception:
                pass
        try:
            f = gui.text_font
            if f:
                return f
        except Exception:
            pass
        return u"DejaVuSans.ttf"

    _IOS_INPUT_FONT = _ios_input_font()


screen ios_keypad(prompt=u"", default=u"", limit=32, allow=None):

    modal True
    zorder 500

    default _txt = (default or u"")

    add Solid("#000000cc")

    frame:
        background Solid("#11161d")
        xalign 0.5
        yalign 0.5
        padding (28, 22)
        vbox:
            spacing 14

            text prompt:
                font _IOS_INPUT_FONT
                size 26
                color "#e6edf3"

            frame:
                background Solid("#0b0f14")
                xfill True
                padding (14, 10)
                text (u"[_txt]|" if _txt else u"|"):
                    font _IOS_INPUT_FONT
                    size 30
                    color "#7ee787"

            for _row in _IOS_KEYPAD_ROWS:
                hbox:
                    spacing 8
                    for _ch in _row:
                        textbutton _ch:
                            action SetScreenVariable(
                                "_txt",
                                _ios_key_add(_ch, _txt, limit, allow),
                            )
                            text_font _IOS_INPUT_FONT
                            text_size 26
                            xsize 74
                            ysize 58

            hbox:
                spacing 10
                textbutton u"退格":
                    action SetScreenVariable("_txt", _ios_key_del(_txt))
                    text_font _IOS_INPUT_FONT
                    text_size 24
                    xsize 130
                    ysize 56
                textbutton u"清空":
                    action SetScreenVariable("_txt", u"")
                    text_font _IOS_INPUT_FONT
                    text_size 24
                    xsize 130
                    ysize 56
                textbutton u"取消":
                    action Return(u"")
                    text_font _IOS_INPUT_FONT
                    text_size 24
                    xsize 130
                    ysize 56
                textbutton u"确定":
                    action Return(_txt)
                    text_font _IOS_INPUT_FONT
                    text_size 24
                    xsize 170
                    ysize 56


init -870 python:

    _ios_input_orig = renpy.input

    def _ios_input(
        prompt=u"",
        default=u"",
        allow=None,
        exclude=None,
        length=None,
        with_none=None,
        screen=u"input",
    ):
        """替换 renpy.input：用自带键盘收字符串。

        失败（比如屏幕弹不出来）就退回原生实现，保证游戏不崩。
        """
        try:
            return renpy.call_screen(
                "ios_keypad",
                prompt=(u"%s" % (prompt,)),
                default=(u"%s" % (default or u"",)),
                limit=(length or 32),
                allow=allow,
            )
        except Exception:
            return _ios_input_orig(
                prompt, default, allow, exclude, length, with_none, screen
            )

    _ios_input_box = _ios_input_os.environ.get("RENPY_IOS_BOX") == "1"

    if _ios_input_box or renpy.ios:
        renpy.input = _ios_input