# StoreScout

An agent that finds online stores likely to buy a Seller's product, using only evidence from the
stores' own public pages. (Technical terms such as "embedding" live in `learn/GLOSSARY.md`; this file
is only the business language.)

## Who is involved

**Seller**:
The company the agent works for: a startup that sells a tool to online stores (e.g. an AI support
tool, a reviews app).
_Avoid_: Client, user, customer (ambiguous: the Seller has customers too)

**Store**:
An online shop being checked as a possible customer of the Seller.
_Avoid_: Lead, prospect, company, merchant

**Non-shop**:
An entry in the Store list that is not an online shop (e.g. an AI software company); its correct
Verdict is always Skip.
_Avoid_: Trap, bad lead

**Store list**:
The list of Stores given to the agent to check. Making the list is not the agent's job.
_Avoid_: Leads, database, seed

## What is found

**Signal**:
One observable fact about a Store taken from its public pages, such as "runs on Shopify" or "has a
60-day returns policy".
_Avoid_: Feature, attribute, data point

**Tech Signal**:
A Signal about which software a Store uses, found by matching known fingerprints in the page source.

**Read Signal**:
A Signal that needs reading and understanding the page, such as what the Store sells or how complex
its returns policy is.

**Evidence**:
The source URL plus the exact text or code snippet that proves a Signal. A Signal without Evidence
is not used.
_Avoid_: Source, proof, citation

## How a Store is judged

**Checklist**:
The Seller's list of questions that decide whether a Store is worth contacting.
_Avoid_: Criteria, rubric, score

**Answer**:
The result of one Checklist line for one Store: Yes, No or Can't tell, with its Evidence.

**Deal-breaker**:
A Checklist line where a No means Skip, whatever the other answers.

**Verdict**:
The overall decision for a Store: Contact, Maybe or Skip.
_Avoid_: Tier, score, rating

## How the agent is tested

**Answer key**:
The trusted correct answers for a set of Stores (installed tools, Verdict), used to measure how
often each approach is right.
_Avoid_: Ground truth, gold set, labels

**Approach**:
One way of judging Stores that is compared against the others, such as "AI does everything" or
"StoreScout (full)".
_Avoid_: Variant, baseline, method

**Made-up claim**:
A claim whose quoted Evidence does not appear on the page it cites.
_Avoid_: Hallucination (fine in interviews, but not as a project term)

## Output

**Draft**:
A short first email from the Seller's rep to a Contact Store's team, waiting for a human to approve,
edit or reject it.
_Avoid_: Message, outreach
