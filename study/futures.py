"""Day-session opens of the big index future, chained across contract rolls."""
import pandas as pd


OPEN, CLOSE = 3, 6  # columns of the TAIFEX file


def day_prices(rows: list[list[str]], field: int = OPEN) -> pd.DataFrame:
    """Day-session prices by day and contract month, without night sessions, spreads and weekly contracts."""
    keep = [(r[0], r[2].strip(), r[field].strip()) for r in rows if r[17].strip() == "一般"]
    df = pd.DataFrame([k for k in keep if len(k[1]) == 6 and k[1].isdigit()], columns=["day", "month", "price"])
    df["day"] = pd.to_datetime(df["day"], format="%Y/%m/%d")
    df["price"] = pd.to_numeric(df["price"].replace("-", None))
    return df.pivot(index="day", columns="month", values="price")  # raises on duplicates


def settlement_days(opens: pd.DataFrame) -> set[pd.Timestamp]:
    """The last day each contract traded, read from the data because holidays move it."""
    # Only months that have started: a far month with no open on the data's last day is not a settlement.
    started = [m for m in opens.columns if m <= f"{opens.index[-1]:%Y%m}"]
    last = {opens[m].last_valid_index() for m in started}
    return last - {opens.index[-1], None}


def _held(opens: pd.DataFrame, settlements: set[pd.Timestamp]) -> dict[pd.Timestamp, str]:
    """Contract to hold from each day's open: the nearest month, or the next one on its settlement day."""
    last = {m: opens[m].last_valid_index() for m in opens.columns}
    held = {}
    for day in opens.index:
        alive = sorted(m for m in opens.columns if last[m] is not None and last[m] >= day)
        held[day] = alive[1] if day in settlements else alive[0]
    return held


def _open(opens: pd.DataFrame, day: pd.Timestamp, month: str) -> float:
    price = opens.at[day, month]
    if not price > 0:
        raise ValueError(f"no price for {month} on {day:%Y-%m-%d}")
    return price


def entry_price(opens: pd.DataFrame, settlements: set[pd.Timestamp]) -> pd.Series:
    return pd.Series({d: _open(opens, d, m) for d, m in _held(opens, settlements).items()})


def open_to_open(opens: pd.DataFrame, settlements: set[pd.Timestamp]) -> pd.Series:
    """Return from each day's price to the next day's, always within one contract. Also works on closes."""
    held, days = _held(opens, settlements), opens.index
    r = {d: _open(opens, n, held[d]) / _open(opens, d, held[d]) - 1 for d, n in zip(days, days[1:])}
    return pd.Series(r).reindex(days)


def forward_return(daily: pd.Series, hold: int) -> pd.Series:
    """For a signal known after day T's close: return from the open of T+1 to the open of T+1+hold."""
    return (1 + daily).rolling(hold).apply(lambda x: x.prod(), raw=True).shift(-hold) - 1
