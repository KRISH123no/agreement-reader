from fineprint.values import plain, values


def kinds(text: str) -> list[tuple[str, float]]:
    return [(v.kind, v.amount) for v in values(text)]


def test_rupees_in_the_ways_agreements_write_them():
    assert kinds("a deposit of Rs. 1,50,000/- (Rupees One Lakh Fifty Thousand only)") == [
        ("money", 150000.0)
    ]
    assert kinds("rent of Rs 22,000 per month") == [("money", 22000.0)]
    assert kinds("a loan of Rs. 6 lakhs") == [("money", 600000.0)]
    assert kinds("INR 2.5 crore") == [("money", 25000000.0)]
    assert kinds("₹3,500") == [("money", 3500.0)]


def test_durations_come_out_in_months_and_remember_their_unit():
    (value,) = values("for a period of 11 (eleven) months")
    assert (value.kind, value.amount, value.unit, value.say()) == (
        "duration",
        11.0,
        "month",
        "11 months",
    )
    (value,) = values("two (2) months' notice")
    assert value.amount == 2.0
    (value,) = values("within 30 days of vacating")
    assert value.unit == "day" and value.say() == "30 days" and value.amount == 1.0
    (value,) = values("a term of 3 years")
    assert value.amount == 36.0 and value.say() == "3 years"
    (value,) = values("with one month's notice")
    assert value.say() == "1 month"


def test_instalments_are_months():
    assert ("duration", 48.0) in kinds("repayable in 48 equated monthly instalments")
    assert kinds("over 60 EMIs") == [("duration", 60.0)]


def test_per_cent_however_it_is_spelt():
    assert kinds("8.75% per annum") == [("percent", 8.75)]
    assert kinds("12.5 per cent per annum") == [("percent", 12.5)]
    assert kinds("increase by 5 percent") == [("percent", 5.0)]


def test_nil_is_a_value_too():
    assert kinds("Prepayment charges: Nil") == [("nil", 0.0)]
    assert kinds("may be repaid without any penalty") == [("nil", 0.0)]
    assert kinds("no foreclosure charges") == [("nil", 0.0)]


def test_a_sentence_with_no_figures_has_none():
    assert values("The Tenant will not sublet the house.") == []


def test_plain_rewrites_figures_and_nothing_else():
    assert plain(
        "a deposit of Rs. 1,50,000/- (Rupees One Lakh Fifty Thousand only), refundable"
    ) == ("a deposit of ₹150000 , refundable")
    assert plain("for 11 (eleven) months from June") == "for 11 months from June"
    assert plain("The Tenant will not sublet.") == "The Tenant will not sublet."
