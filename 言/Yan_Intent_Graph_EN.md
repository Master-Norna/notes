# One graph per long task: Yan records conclusions, not steps

Halfway through a long task the earlier conversation gets compacted, a new answer starts, a timer wakes the agent up — and it has to know where it stands. The common answer is a task list: step one, step two, step three. Yan keeps something else: a graph of which conclusions have to hold for the work to stand, each with its premises and its evidence.

A list goes stale; a conclusion does not. "Step three: run the tests" gets ticked when it is done, but the tests may go red again later. "The tests pass" holds only while they actually pass, and the moment the evidence changes it drops back to needs-review.

The graph lives in `.yan/图.json` in the working directory and rides along with memory on every turn. Change the conversation, compact the context, wake up in a fresh answer — it is the same file. Memory records how things are done, the graph records what holds: paths you worked out and habits you settled go to memory, conclusions to be established and progress go to the graph. Its public description is in Yan's [docs/work.md](https://github.com/Master-Norna/yan/blob/main/docs/work.md).

## An item is a conclusion, not an action

Every item in the graph is a statement that has to hold, plus three things: how to count it as holding (`check`), which items it depends on (`needs`), and what backs it (`anchors`).

"Run the tests" is not a conclusion, because it ends when it is done, and having run is not having passed. "The tests pass" is a conclusion: it has a criterion, and if it fails it does not hold. "Send the draft to the user" is not a conclusion; "the user approves this revision" is, and the evidence can be a sentence in the chat or a signed file.

The difference only shows up in long work. An action is one-shot and gone when done; a conclusion persists — true today, no longer true tomorrow when its evidence moves. What the agent needs is not "what I did" but "what still holds".

## Premises are conclusions too

An item's premises are not "which step comes first" but "which conclusions have to stand first". The root of a blog post is "this draft is published and verified"; it can depend directly on "the Chinese draft is final" and "the GitHub version is final", or be split into "published to the platform" and "the online copy verified" — each a conclusion with evidence of its own.

Premises can cross modules. When one item unfolds into many steps it becomes a module, its details point at it with `in`, and the module serves as an implicit premise through the items that close it — the ones that stand last inside it. "The evaluation passes" depends on "training reached step N", on that step alone, not on the whole training module.

When a premise fails, marking an item as holding is refused. Work you finished whose premise does not stand is still in progress — "I did my part" and "this thing holds" are two different statements.

## What backs it: four kinds of evidence

An item needs something behind it. The graph accepts four kinds:

- File: a bare path; when the content hash changes, the item drops to needs-review.
- Directory: prefixed `dir:`, the whole tree, additions and deletions included.
- Probe: prefixed `cmd:`, the output of one command. External state — deployments, services, dependency versions — is covered with this.
- Test: prefixed `test:`, whether one command passes, judged only by exit code 0.

From weakest to strongest: files are cheapest, re-read after every tool round; tests are the most expensive, run only at the start of an answer, when sealing an item, and before wrapping up. Probes and tests follow the permission mode: under ask-first, only the clearly read-only ones run on their own.

At the moment an item is sealed, the program records the fingerprint of each piece of evidence and the revision of each premise's wording. From then on, if evidence changes, wording changes, or a premise is added afterwards, the item drops to needs-review — not back to in-progress, but "the basis on which this used to hold is gone, take a look".

## Conclusions propagate upward

When a premise later drops to needs-review, everything above it no longer counts as standing. This propagation is what makes the graph a graph: not a pile of ticks, a directed dependency net.

An example: the root "published to the platform and verified" was sealed, backed by the article page and a check script. Then the platform edited a line of the article, the `cmd:` fingerprint changed, that item dropped to needs-review, and the root above it no longer counted as standing. What the agent sees on its next turn is "root needs review", not "done".

![On one graph, when an item's evidence changes, it and the root above it both fall back to needs-review](assets/fig1-propagation.png)

In the left panel all three items are sealed: the root carries a `test:`, the publish item a `cmd:`, the final-draft item a `file:`. In the right panel the platform changed a line of the article, the `cmd:` fingerprint no longer matches, the publish item drops to needs-review, and the root above it no longer stands; the final-draft item below never moved, and its untouched file evidence cannot save it.

When the same item is refused for the third time within one answer, the program calls it a standoff and lays out the other items that share one piece of evidence and were refused as well. It only points it out, it does not block — a standoff usually means the wrong criterion was picked, and changing the check beats trying again.

## Three states that are not standing

Borrowing an external conclusion instead of establishing it is marked `assumed`, with the source in `note`; it counts as standing, and the number of borrowed items is tallied upward. Being stuck on a person who has to decide is marked `waiting`; it does not count as standing, and a different conversation still shows who it is stuck on.

A path walked and found blocked is marked `dropped`: it does not count, does not go on the graph, and stays as a signpost; the graph handed to the model names it, so nobody walks it twice. When the plan changes or an item was written wrong, it is marked `removed`, taken off entirely, and any premise pointing at it is erased with it.

One more state is computed rather than marked: stray. The graph already has a root, and an item has nobody depending on it and is not declared a root — most likely a step in hand that was never wired to the item it supports, quietly becoming another root. A later batch that would add a stray is refused, with a hint to put it in `needs`, fold it into a module, or mark it as a guard if that is what it is.

## A guard is not a conclusion

Conditions to be kept at all times do not belong to the graph; they belong to guards. The difference is delivery: a conclusion is something to establish, a guard is a line that must not be crossed while working.

"Tests must pass before wrapping up after a change" is a guard; "the tests pass" can be a conclusion. "The public interface does not change" is a guard; "this revision of the interface is final" is a conclusion.

A guard can hang a hook when one fits. If it restricts a class of actions, the guard carries a regex `on`, matched against the step about to be taken: the command line, a file path, a URL, a tool name. From then on, any step with side effects that matches it is checked before it runs: with a `test:` attached, the test runs first and a failure means the step is not taken; without one, the guard is a prohibition and a match means the step is not taken; marked `ask`, it is a gate — the test has to pass and a person still has to approve.

Hooks block actions; the closing re-check blocks results. A guard that restricts results carries a `test:`; whichever answer has touched anything re-runs it before wrapping up, and a failure blocks once, then the work goes on. A guard has no progress and takes no premises — it is not something to deliver.

## When the root stands, the work is closed

A directory can hold several jobs in turn, one root each. When a root is sealed, every item reachable from it is closed: no longer attached, no longer compared against evidence, no longer counted in progress — shown on the card only.

Closure is not stored; the program computes it from the graph. So an old job does not come back because later work touched the same file or an old directory was cleared again; the graph is per-job, and anything that has to hold forever belongs to guards.

To pick the work back up, find it in the file, set the root back to in-progress, or name it as a premise of a new item. When a root that is open can reach it, it opens again, and only then is its evidence compared again.

## One comparison before wrapping up

If this answer touched the graph, or evidence attached to it changed during this answer, the model is stopped once when it tries to wrap up: the graph as it stands is laid out, along with the items that dropped to needs-review during this answer and the files changed with no evidence covering them, and it is asked to judge against the user's own words whether it can wrap up.

It stops once and does not verify in the model's place. Whether to send a helper to double-check is its own call. After the comparison, if it wraps up without touching anything else, that paragraph still stays outside as part of the reply.

## What a graph looks like

Drawing the graph for "one draft published to the platform", the shape is roughly this:

```json
{
  "nodes": {
    "这篇稿子发出去并核验": {
      "claim": "稿子按审后发布到平台，线上正文与导入稿一致",
      "check": "匿名访问文章页，数节、代码块、表与图",
      "needs": ["平台发布"],
      "anchors": ["test:python .yan/csdn-20261207/check_online.py"],
      "state": "doing",
      "root": { "ask": "把这篇发到 CSDN", "at": "2026-12-07T05:00:00.000Z" }
    },
    "中文稿定稿": {
      "claim": "中文稿按审后定稿，平台稿只改链接与图片",
      "check": "与 GitHub 定稿逐段对照，差异只在链接与图片地址",
      "needs": [],
      "anchors": ["中文稿.md"],
      "state": "done",
      "seal": { "rev": 3, "premises": {}, "prints": { "file:中文稿.md": "..." } }
    },
    "平台发布": {
      "claim": "文章已发布到平台，正文与导入稿一致",
      "check": "文章页可访问，标题与发布时间在",
      "needs": ["中文稿定稿"],
      "anchors": ["cmd:curl -s -o /dev/null -w '%{http_code}' <文章页>"],
      "state": "waiting",
      "note": "等用户点名发哪个平台"
    }
  }
}
```

The three items differ in state and evidence: the root is `doing` with a test attached; the final-draft item is `done` with a file fingerprint; the publish item is `waiting` for a call, which does not count as standing, with a `note` saying who it waits on and what for. The root's `root.ask` keeps the user's own wording of the request.

The graph does not judge for the person. The program only compares fingerprints; whether something holds is the model's own reading of each item's criterion. Its use is to give "what still holds right now" a shared answer — another answer, another conversation, a wake-up call all see the same one.
