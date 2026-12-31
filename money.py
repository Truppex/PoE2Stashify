"""Format prices consistently: English with thousands commas, German with thousands dots and decimal comma."""
import i18n

UNITS = {"auto": "Automatic (Divine from 1 Divine)", "ex": "Always in Exalted", "div": "Always in Divine"}


def num(v, dec=0):
    s = f"{v:,.{dec}f}"
    if i18n.LANG != "de":
        return s
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def plain(v, dec=4):
    """Number without thousands separators, for tables and CSV (so Excel recognizes it as a number)."""
    s = f"{v:.{dec}f}".rstrip("0").rstrip(".") if dec else f"{v:.0f}"
    s = s or "0"
    return s.replace(".", ",") if i18n.LANG == "de" else s


def ex(v):
    a = abs(v)
    return num(v, 0 if a >= 10 else 1 if a >= .1 else 2) + " ex"


def div(v):
    a = abs(v)
    return num(v, 0 if a >= 100 else 1 if a >= 1 else 2 if a >= .1 else 3) + " div"


def fmt(value_div, rate, unit="auto"):
    """Price in Divine -> text in the chosen unit."""
    if unit == "div" or unit == "auto" and abs(value_div) >= 1:
        return div(value_div)
    return ex(value_div * rate)


def other(value_div, rate, unit="auto"):
    """The same value in the other unit, shown as a secondary figure."""
    return ex(value_div * rate) if fmt(value_div, rate, unit).endswith("div") else div(value_div)


def signed(value_div, rate, unit="auto"):
    """Change with sign, e.g. "+12 div" or "−340 ex"."""
    return ("+" if value_div >= 0 else "−") + fmt(abs(value_div), rate, unit)


def short(text):
    """Short form for very small tags: "12 ex" -> "12", "1.5 div" -> "1.5d"."""
    return text.replace(" div", "d").replace(" ex", "")


def percent(p):
    if p is None:
        return "–"
    arrow = "▲" if p > .5 else "▼" if p < -.5 else "▶"
    return f"{arrow} {num(abs(p), 0 if abs(p) >= 10 else 1)} %"
