# Measuring it on your own documents

Real agreements have real names and addresses in them, so none are in this
repository and none should be. `evaluation/private/` is ignored by git; put
them there.

1. Copy the PDFs or text files into `evaluation/private/`.
2. Read each one yourself and write down what it says, in a labels file shaped
   like [`labels/published.json`](labels/published.json): for every clause,
   either the figure (`{"kind": "money", "amount": 25000}`) or `"silent"`.
   Durations are in months; a day is a thirtieth of one.
3. Score it:

```bash
python -m fineprint.score evaluation/private/labels.json
```

Label before you run the reader, not after. A label written while looking at
the reader's answer tends to agree with it.

`labels/published.json` covers two specimens that lenders publish themselves.
Download them from the URLs in that file into `evaluation/private/` to
reproduce the numbers in the main README.
