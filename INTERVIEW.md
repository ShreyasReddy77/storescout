# Interview questions

15 questions a founder or interviewer is likely to ask about StoreScout. Questions only: Shreyas
answers them out loud in a `drill`.

## The idea

1. In 30 seconds: what does StoreScout do, and who would pay for it?
2. Tools like BuiltWith and Store Leads already exist. Why build this, and what is new about it?

## How it works

3. Walk me through what happens to one Store, from its URL to a Verdict and a Draft.
4. Which parts does the AI do and which does plain code do? Why split it that way?
5. How do you know the AI didn't make up a quote? What happens when it does?
6. You wrote the agent loop by hand instead of using LangChain. Why, and what does the loop do?

## The measurement

7. How did you build the Answer key, and why should anyone trust it?
8. StoreScout lost to plain AI on the large model, 22 against 30. Why, and why did you publish it?
9. What is the "Same Stores" column, and why not just drop the Stores that failed?
10. The judge is the same model you're comparing. Isn't that a problem?
11. 50 Stores is small. What can and can't you conclude from it?

## Failures and trade-offs

12. What is the most expensive mistake StoreScout makes, and how would you fix it?
13. Your Evidence check threw away a true quote. Is the check worth it? What would you change?

## Engineering

14. How did you keep the whole project at $0, and what happens when you hit a rate limit?
15. What did you do so the public demo can't leak private data or be abused?
