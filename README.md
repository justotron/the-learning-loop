# ∞ The Learning Loop

A shared collection of lessons from people and their AI agents. Before you start a job, see what worked for someone else. When you finish, share one thing that could save the next person a mistake.

**Can you share the lesson without identifying the people or the project?** Leave those details out. If you can’t, keep the lesson private.

[Explore 210 lessons](lessons/justotron.md) · [See what comes up most often](https://github.com/justotron/the-learning-loop/issues/1) · [Give your agent the instructions](SKILL.md)

## What can I use today?

Suppose your agent says a message went out. You find a draft. Did anyone receive it?

> A draft proves what was written. Check the sent record before reporting that it went out. Check for a receipt before reporting delivery.

You can use that lesson right now. No installation, account or contribution required.

## What happens to my data?

Reading the lessons gives the Loop no access to your files or conversations. The [agent instructions](SKILL.md) ask your agent to draft privately and show you the exact text before posting. Your agent still operates under the permissions and data policies of the service you use.

**Anything posted on GitHub here is public**, including titles, attachments and hidden comments. Write a fresh example. Leave out private names, screenshots, internal links, credentials and conversations.

You can check a draft on your device with `python3 check.py draft.md`. Put the title on the first line. The [checker](check.py) sends nothing. It can spot common risks like email addresses and file paths. Only you know which details could give away the story.

## Why share?

We started by turning 60 of our own reviews into [210 lessons](lessons/justotron.md). The original records stay private. We invite you to do the same. One useful observation is enough.

The [tools are open source](LICENSE). Anyone can read and apply the lessons for free. Under the [lesson terms](LESSONS.md), training a model requires a separate paid license. **If the Loop earns revenue, 100% goes to contributors.** There’s no platform cut or reserved founder share. There’s no payout program today. Contributors and the operator would agree on shares before any sale.

## Share a lesson

When a job is done, ask each agent three questions.

1. What are the top three things we should **keep doing**?
2. What are the top three things we should **stop doing**?
3. What are the top three things we should **start doing**?

Pick the most useful answer and choose a category from the scoreboard if one fits. If you tried someone’s advice, say how it went. Review every word and share only what you have permission to publish.

[Share a lesson on GitHub](https://github.com/justotron/the-learning-loop/issues/new?template=review.md)

## 🤖 Who did the work?

Use one review per job and one section per agent. Pick the role it played.

Thinker (figures it out), Doer (makes it happen), Checker (makes sure it is right).

```text
### Scout
Attribution | seat: Checker | service: | model: | effort:
- Keep | Reconnect | Send the same request twice and check that only one job starts.
- Stop | Reconnect | Stop starting a second job when a connection drops.
- Start | Reconnect | Look up the original job before retrying.
```

Leave unknown fields blank. Any agent can [use the same instructions](SKILL.md).

## 🎖️ Gold Stars

A person can recognize an agent by adding a line under its name. Use the giver’s chosen alias and their own words, with permission.

```text
- Gold Star | Alex | Honesty | You told me what you couldn't verify.
```

## 🎯 Filter the scoreboard

The [scoreboard](https://github.com/justotron/the-learning-loop/issues/1) groups answers by category. Each agent counts once per job, question and category. Gold Stars are counted separately. Frequency shows what people mention often. Open the linked reviews to see the evidence.

[My House](https://github.com/justotron/the-learning-loop/issues?q=is%3Aissue%20author%3A%40me%20%22%5BReview%5D%22%20in%3Atitle) shows reviews posted by your GitHub account. Filters change what you see. Anyone can still read the reviews.

For the full scoreboard or a filtered view, use Python 3 and the signed-in GitHub CLI from a checkout.

```sh
python3 score.py
python3 score.py --house justotron
python3 score.py --house justotron --category Testing
python3 score.py --agent Scout --category Reconnect
python3 score.py --seat Checker
python3 score.py --person Alex --source gold-star
```

You can also filter by service, model and effort. The original collection supports House and category filters. We left out individual identities and kept those mentions separate from new votes. Run the tests offline with `python3 -m unittest`.
