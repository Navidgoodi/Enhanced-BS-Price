"""Jalali (Iranian solar Hijri) calendar helpers and TSE option-name parsing."""

import datetime

import jdatetime as jdt


def jalali_to_gregorian(jdate_str):
    """Convert a Jalali date string (``'1403/07/30'`` or the short ``'03-07-30'`` form) to a date."""
    if len(jdate_str) < 10:
        jyear, jmonth, jday = "14" + jdate_str[0:2], jdate_str[3:5], jdate_str[6:9]
    else:
        jyear, jmonth, jday = jdate_str[0:4], jdate_str[5:7], jdate_str[8:10]
    g = jdt.JalaliToGregorian(int(jyear), int(jmonth), int(jday))
    return datetime.date(g.gyear, g.gmonth, g.gday)


def parse_strike_and_expiry(name):
    """Parse a TSE option contract name of the form ``...-<strike>-<expiry>`` into (strike, expiry)."""
    n1, n2 = name.find("-"), name.rfind("-")
    if n1 == n2 or n1 < 0 or n2 < 0:
        return None, None
    return float(name[n1 + 1:n2]), name[n2 + 1:].strip()
