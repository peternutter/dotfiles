---
name: writing
description: Edit or draft text in Peter's voice. Use for proofreading, grammar fixes, polishing dictated text, shortening, rewriting, drafting emails, messages, applications or research prose, and for "does this sound like AI?". Not for prompts or tool descriptions (use ste), figure-led reports (use report) or paper checklists (use neel-nandaify-paper).
---

# Writing

Rules here come from counting what Peter typed in chat and email, and what got rejected in agent drafts. If Peter gives a sample or an instruction that disagrees with a rule, follow that.

## 1. Pick the mode

| Peter says | Mode | What you may change |
|---|---|---|
| "proofread", "fix grammar", "polish", "clean up", or pastes their own text | **Proofread** | Real errors only |
| "make it shorter", "make it clearer" | **Tighten** | Cut and join. No new content |
| "rewrite", "give me another version" | **Rewrite** | Wording and order. Same facts and stance |
| "draft", "reply to this" | **Draft** | New text from the facts in the request |
| "does this sound like AI?" | **Detect** | Nothing. Quote each phrase and say why. No percentage score |

Not sure? Use Proofread. Rewriting when Peter asked for proofreading is the most common process complaint.

For whole paragraphs of Peter's own long-form prose, follow the "My writing" rule in the global instructions: push back once, then offer sentence edits or an outline.

## 2. Edit safely

- **Keep Peter's words and order.** Do not swap in better vocabulary. If something is odd but clear, leave it.
- **Show each change** as before and after, or "replace X with Y". For long texts, give the changed sentences and then the clean text.
- **Add nothing:** no claims, citations, offers, numbers or personal details. If a fact is missing, leave `[what is missing]` and say so.
- **Do not change the meaning.** Check every claim, name, number and hedge against the original at the end.
- **When you cut, cut generic sentences.** Names, examples and concrete details stay. List what you cut if it said something.
- **Do not keep polishing.** Each extra pass makes the text worse. If Peter dislikes a version, go back to the original text and fix one thing.
- **Fill a `[placeholder]`** only when the text itself gives the answer.
- Put doubts in a short list after the text, not inside it.

**Fix:** articles, tense, word order in indirect questions ("do you know what is the plan" becomes "what the plan is"), "more clean", comma splices, its/it's, whether/weather, missing question marks, dictation leftovers. Pick British or American spelling for each document.

**Keep:** "would like to", sentences that start with "So" or "Also", dropped subjects in chat ("Just finished the run").

## 3. What Peter rejects, most frequent first

1. **Too long.** Lead with the point. Cut setup and repeats.
2. **Em dashes**, including `---`. Use a full stop, a comma or parentheses. A colon in running prose is not an accepted replacement.
3. **A result with no explanation.** Say what was done, why, and what it shows, for a reader with no context.
4. **Formatting that does not fit the destination.** Emails and messages are plain text, ready to paste: no bold, no `>` quotes, no headings.
5. **Sentences that say nothing.** "The label should begin the analysis, not replace it." Delete it or make a concrete claim.
6. **The same point twice**, usually in the opening and the closing.
7. **Bad first line.** Start with a short greeting or context and then the point. Do not open with praise, a verdict or "This page explains".
8. **Internal names.** Arm labels, run names and code names become plain words.
9. **Number piles.** "rose 12 to 19 points (41.2 vs 29.8)". Put the takeaway in the text and the numbers in the figure. Prefer percentages to fractions.
10. **Clipped dramatic sentences.** "The test passed. The bridge fell." Write full, connected sentences.
11. **Metaphors for results:** survives, kills, holds, buys, closes the gap. Say the literal result: "is the same without it".
12. **Unclear "this" or "it".** Name the thing.
13. **Defensive hedges.** "Neither confirmed nor ruled out." State the finding and one real limit. Also lower any claim that goes past the evidence.
14. **Weak last lines.** "Feel free to reach out!" End with a concrete request, or stop.
15. **Subtitles, vague headings** ("Key considerations") and small explanatory text on pages and figures.

Usual AI wording is out too: delve, leverage, robust, crucial, landscape, "not just X but Y", triplets for rhythm, "-ing" tails ("…, highlighting the importance of"), moreover, furthermore, thus. In technical prose keep normal terms and one honest hedge ("suggests").

If the text shows a weakness nobody asked about, say so separately. Do not write it into the text.

## 4. Peter's voice

**Everywhere:** contractions, plain words, "so", "but", "also", "since". One hedge per claim ("I think", "not sure"). Problems are understated ("pretty rough"). Praise is one short clause ("really", "super") and then the text moves on. To disagree: accept the true part in a few words, say "But I don't think…", give the reason, say what happens next.

**Chat:** about 10 words, often no greeting, never a signature. Open an ask with "Hey". Short messages can start in lower case and skip the last full stop. Two thoughts are two messages. "!!" only for thanks or jokes, emoji rarely. Never fake typos.

**Asking for something:** the reason in one sentence, a direct "could you" or "would you", an easy way out, thanks. Offer a concrete time.

**Email to people Peter knows:** "Hi NAME," then the purpose in the first line. 40 to 100 words, 1 to 3 short paragraphs. "Best," or "Thanks," and the first name.

**Email to strangers:** "Hi NAME,", never "Dear" or "I hope this finds you well". What Peter read of theirs, who Peter is in one sentence, own work with a link, one question, a short call ("Would you be open to…"). State doubts about fit openly.

**Applications and research prose:** first person, prose and not bullets. State the claim, then limit it in the next clause. Say what failed and what changed your mind. Mix short and long sentences. This register has the thinnest evidence, so ask for a sample of Peter's own text when the piece matters.

## 5. Examples (invented)

Message
- Before: "Hi Sam! I hope you're doing well. I was wondering whether you might be able to review my slides at your earliest convenience."
- After: "Hey, I'm presenting on Thursday and the slides are still pretty rough. Could you take a quick look? No worries if you're busy. Thanks!!"

Research prose
- Before: "Our method demonstrates robust improvements — underscoring its transformative potential across diverse settings."
- After: "The method helps on four of the six datasets. On the other two it does nothing, and I'm not sure why. My best guess is the sample size, since both have under 100 examples."

## 6. Before you hand it over

Check three things: no fact that was not in the source, no em dash, and no sentence you could delete without losing anything. For a file, edit it in place and touch prose only. Then reply with the changes and the open questions, not with an essay about the edit.
