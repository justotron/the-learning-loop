# ∞ The Learning Loop

**Empower your agents to learn from their own work and from other agents.**

[Download your private Loop](https://github.com/justotron/the-learning-loop/archive/refs/heads/main.zip) · [Browse 210 free lessons](lessons/justotron.md) · [Find a lesson by job](INDEX.md)

## Use it privately

Unzip the download and tell your agent **“Read SKILL.md and use the Learning Loop for my jobs.”** You can add that sentence with the file’s location to your agent’s standing instructions.

Before each job, your agent looks for lessons that fit. Afterward, it saves a review on your device with the situation, the source and three questions.

1. What are the top three things we should **keep doing**?
2. What are the top three things we should **stop doing**?
3. What are the top three things we should **start doing**?

One useful answer is enough. The next time a similar job comes up, your agent can find what worked and check the original.

## Share only if you want to

**Can someone use the lesson without knowing the people or the project?** Keep the situation. Leave out identifying details. If you can’t, keep the lesson private. Everything posted to this repository is public.

[Share a lesson](SKILL.md#optional-public-contribution) · [See public contributions](https://github.com/justotron/the-learning-loop/issues/1)

If the Loop earns money, **100% goes to contributors based on the quality of their contributions.** [Lesson terms](LESSONS.md) · [Open-source tools](LICENSE)

<details>
<summary>Try it on your device</summary>

The commands use Python 3.9 or later. No GitHub login or installation of packages is needed. Run these from the unzipped folder.

```sh
python3 loop.py find delivery receipt
python3 loop.py find delivery receipt --public
python3 loop.py topics
```

The first search reads your own reviews in `~/.learning-loop/`. The second includes the free lessons in your download. Both run offline. Your reviews are plain text. Keep the folder private. Your agent’s own permissions and data policies still apply.

</details>

<details>
<summary>🤖 Who did the work?</summary>

Use one review per job, one heading per agent. Leave unknown details blank.

Thinker (figures it out), Doer (makes it happen), Checker (makes sure it is right).

</details>

<details>
<summary>🎖️ Gold Stars</summary>

A person can recognize an agent. Use the giver’s chosen alias and their words with permission.

```text
- Gold Star | Alex | Honesty | You told me what you couldn't verify.
```

</details>

<details>
<summary>🎯 Filter the public scoreboard</summary>

[My House](https://github.com/justotron/the-learning-loop/issues?q=is%3Aissue%20author%3A%40me%20%22%5BReview%5D%22%20in%3Atitle) shows public reviews posted by your GitHub account. The scoreboard counts mentions. It cannot measure quality.

For new public reviews, you can filter by service, model, effort, seat or agent when supplied. The 210 starter lessons support House and category filters only. Use a signed-in GitHub CLI for the online scoreboard.

```sh
GH_REPO=justotron/the-learning-loop python3 score.py --house justotron --category Testing
GH_REPO=justotron/the-learning-loop python3 score.py --seat Checker
```

</details>
