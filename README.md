# agreement-reader

[![CI](https://github.com/KRISH123no/agreement-reader/actions/workflows/ci.yml/badge.svg)](https://github.com/KRISH123no/agreement-reader/actions/workflows/ci.yml)

**What did I actually agree to?** Reads a rental agreement or a loan sanction letter and pulls
out the clauses that cost money. Each one comes with the sentence it is in and the page. When the
document does not say, it tells you the document does not say.

```
$ fineprint read agreement.txt

agreement.txt — rental agreement, 2 pages

Monthly rent                 ₹22,500                page 2
    “Monthly rent: Rs 22,500”
    but page 1 also says ₹22,000:
      “The Tenant will pay rent of Rs 22,000 per month by the 7th of every month.”

Security deposit             ₹66,000                page 1
    “The Tenant has paid an advance amount of Rs 66,000, which is three months' rent.”

Lock-in period               the document is silent

Notice period                1 month                page 1
    “Either side can end this agreement with one month's notice in writing.”

Rent increase                5%                     page 1
    “The rent will increase by 5 per cent after every 12 months.”

Length of the agreement      24 months              page 1
    “This tenancy is for a period of 24 months from 1 April 2026.”

Late payment                 the document is silent

Maintenance charges          the document is silent

Silent means the words were not found, not that the answer is no. If nothing is written about
lock-in period, late payment, maintenance charges, ask, and get it in writing.
```

And the part I use most — hold something you were *told* up against the paper:

```
$ fineprint check lease.txt "The notice period is 1 month."
The document says otherwise.  (page 2)
  “5. After the lock-in period, either party may terminate this Agreement by giving 2 (two)
  months' prior written notice to the other.”
  - "1" disagrees with "2"

$ fineprint check lease.txt "There is no lock-in period."
The document does not say this, and this passage may say the opposite.  (page 2)
  “If the Licensee vacates within the lock-in period, the Licensee shall pay the licence fee for
  the unexpired part of that period.”
  - the passage and the claim differ on a negation

$ fineprint check lease.txt "The tenant may keep pets."
The document does not say this.
```

There is no language model in it. Nothing is sent anywhere.

## Why it is this narrow

Two kinds of document and fifteen clauses. Not "any contract".

A tool that reads any contract cannot be measured, and a tool that cannot be measured should not
be trusted with a lease. Fifteen named clauses can be checked one by one against a document
someone has read. So that is the size of it:

| Rental agreement | Loan sanction letter |
|---|---|
| Monthly rent | Loan amount |
| Security deposit | Interest rate |
| Lock-in period | Tenure |
| Notice period | Monthly instalment |
| Rent increase | Processing fee |
| Length of the agreement | Prepayment and foreclosure |
| Late payment | Penal charges |
| Maintenance charges | |

## Three answers, not one

| | Means |
|---|---|
| **found** | here is the figure, the sentence, and the page |
| **unclear** | the document raises this, but no figure could be pinned to it — here is the sentence, read it |
| **silent** | the document does not mention it |

Something that can only say "found" will eventually find a thing that is not there. The mistake
this is built not to make is the common one: a lease says *"after the lock-in period, either
party may terminate by giving 2 months' notice"*, and a careless reader reports a two-month
lock-in. The lock-in is named in that sentence and the figure beside it belongs to something
else. There is a test for exactly that sentence.

## Two readings have to agree

A figure is reported only when two separate pieces of code read it the same way. The patterns
in [`values.py`](fineprint/values.py) know how agreements write numbers — `Rs. 1,50,000/-
(Rupees One Lakh Fifty Thousand only)`, `11 (eleven) months`, `48 equated monthly instalments`.
Then [`grounded`](https://github.com/KRISH123no/fact-checker), which has its own number parser,
written for a different job and sharing no code with this one, is asked to find the same
quantity of the same thing in the same passage. If it cannot, the answer drops to *unclear* and
you get the sentence instead of a figure.

`fineprint check` is `grounded` directly: a claim, the document, and one of *says so*, *says
otherwise*, *does not say* — with the passage. Building this found a bug in it. "There is no
lock-in period" came back as supported, by a sentence about *Flat No. 402*: the word "no" was
being matched like any other word. That is fixed there now, with this lease as its test.

## What has been measured, and what has not

The plan was 30 to 50 real agreements, read and labelled by hand, with precision and recall
here. **That has not been done.** I do not have thirty real leases and sanction letters that I
am free to publish, or even to read, and I was not going to invent them and call them real. What
exists is this:

| | Documents | Clauses | Right | Wrong | Invented | Not given |
|---|---:|---:|---:|---:|---:|---:|
| Agreements I wrote myself | 4 | 30 | 27 | 0 | 0 | 0 |
| A lender's published specimen, first run | 1 | 7 | 5 | 0 | 0 | 1 |
| A lender's blank form | 1 | 7 | — | 0 | 0 | — |

**The four I wrote** are a test suite. I wrote the documents and I wrote the labels, so 27 out of
27 (the other three clauses are correctly silent) says the reader handles the phrasings I thought
of. It says nothing about the ones I did not.

**The published specimen** is the only real measurement here: Bajaj Housing Finance's
[digital sanction letter](https://www.bajajhousingfinance.in/documents/37350/54864/DigitalSanctionLetter.pdf),
which they publish with dummy customer details. I labelled it by reading it and ran the reader
on it once before changing anything. It got the rate, the tenure, the processing fee, the
prepayment terms and the penal charge right, each with its page. It missed the loan amount: the
letter says "Sanction amount" and I had only listed "sanctioned amount" and "amount sanctioned".
It reported that clause as *unclear* rather than guessing, which is the failure it is supposed
to have. The letter gives no instalment figure — it says the EMI is decided at disbursal — and
the reader said *unclear* and quoted that line. With the one wording added it reads all six.

**The blank form** is another lender's sanction letter with every field empty. All seven clauses
came back *unclear*. None came back with a figure.

One real document is not an evaluation. To run one on your own agreements — they never leave
your machine — see [`evaluation/README.md`](evaluation/README.md). That is the next thing this
needs, and it needs someone's real paperwork, not more code.

## What it does not do

- **It reads text, not scans.** A photographed agreement has no text in it. It says so and
  stops; it does not do OCR.
- **English only, rupees only.**
- **Fifteen clauses.** Not painting charges, not who pays stamp duty, not the insurance a lender
  bundles in, not what happens to the deposit if you leave early.
- **It finds the first figure for a clause, and mentions the others.** When rent is ₹22,000 on
  page 1 and ₹22,500 in the schedule it shows both and does not decide which one binds you.
  Neither can I.
- **A rent increase is reported as a percentage, without how often.**
- **Silent means the words were not found.** A clause phrased in a way I did not anticipate
  reads as silent. The output says this every time, because the two are easy to confuse and one
  of them is expensive.
- **A table in a PDF can arrive scrambled.** The quote is the text layer as the PDF gives it.
- **"Higher than typical" is not built.** Comparing a penalty against what is usual needs a
  few hundred real documents to say what usual is.
- **It is not legal advice**, and a clause it quotes correctly can still mean something a lawyer
  would read differently.

## Run it

```bash
pip install "fineprint[pdf] @ git+https://github.com/KRISH123no/agreement-reader.git"

fineprint read agreement.pdf
fineprint read sanction-letter.pdf --json
fineprint check agreement.pdf "The deposit is returned within 30 days."
```

To work on it:

```bash
git clone https://github.com/KRISH123no/agreement-reader && cd agreement-reader
pip install -e ".[dev,pdf]"
pytest
ruff check .
python -m fineprint.score evaluation/labels/synthetic.json
```

## Layout

| Path | What is in it |
|---|---|
| `fineprint/clauses.py` | the fifteen clauses and the wording that announces each |
| `fineprint/values.py` | rupees, durations and percentages as agreements write them |
| `fineprint/read.py` | found, unclear or silent; the second reading; `check` |
| `fineprint/document.py` | PDF or text into sentences that remember their page |
| `fineprint/score.py` | scores the reader against a labelled folder |
| `tests/documents/` | four agreements I wrote, and a note saying so |
| `evaluation/` | labels, and how to measure it on documents of your own |

## Licence

MIT.
