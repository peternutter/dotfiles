# Papers and literature reviews

Two passes. The first is small and teaches you the field's own terms. The second is the real search. The scripts search arXiv, Semantic Scholar and Google Scholar, and fetch LessWrong and Alignment Forum posts with all comments. They came from the alignment-hive repo and run with `uv run`.

`$S` below is this skill's `scripts/` folder. `$OUT` is the output folder.

**Quick question ("is there a paper on X?")**: skip the pipeline. Run step 2 with a few queries, or use an OpenAlex connector if your harness has one, read the abstracts and answer.

## Setup

1. `OUT` is `<project>/lit_review_<topic>/`. Add it to `.gitignore`, since PDFs are large.
2. Write the focus to `$OUT/research_proposal.md`: copy the project's proposal, or write half a page after two or three questions to Peter.

## Pass 1: small, about 10 results per source

1. Write 8 to 12 different queries (question, methods, neighbouring fields, synonyms, known authors) to `$OUT/search_terms.json` as a JSON list of strings.
2. Search:
   ```bash
   mkdir -p $OUT/raw_results $OUT/papers $OUT/summaries
   uv run $S/run_searches.py --queries $OUT/search_terms.json --output-dir $OUT/raw_results \
     --scripts-dir $S --arxiv-limit 10 --semantic-scholar-limit 10 --google-scholar-limit 10
   ```
   Semantic Scholar without an API key and Google Scholar often refuse or return nothing. Check the counts
   per source. If only arXiv answered, search the same queries through an OpenAlex connector or Exa.
3. LessWrong and Alignment Forum: search the web with `site:lesswrong.com` and `site:alignmentforum.org`. Save 5 to 10 links to `$OUT/raw_results/lesswrong_urls.json` as `[{"url": ..., "title": ...}]`, then:
   ```bash
   uv run $S/fetch_lesswrong.py --urls $OUT/raw_results/lesswrong_urls.json --output $OUT/raw_results/lesswrong.json
   ```
4. Remove duplicates:
   ```bash
   uv run $S/dedup_papers.py --input-dir $OUT/raw_results --output $OUT/deduplicated.json --threshold 0.85
   ```
5. If the project has a paper library (`papers.bib`, `notes/library/`), reuse its summaries and drop those papers from the list. They are better than what this pipeline makes.
6. Download and convert. Run this in the background:
   ```bash
   uv run $S/process_papers_pipeline.py --input $OUT/deduplicated.json --output-dir $OUT/papers
   ```
   Papers arrive as `.md` files. Start about 5 summary agents at a time as they arrive. If the script dies, run it again: it skips finished files.
7. Build the catalog and write `$OUT/stage1_report.md`:
   ```bash
   uv run $S/generate_catalog.py --summaries $OUT/summaries --papers $OUT/deduplicated.json --output $OUT/catalog.md
   ```
   The important part of this report is the search terms: which worked, which new terms the good papers use, and what to exclude.

## Pass 2: wide

Write 8 to 12 better queries from pass 1 to `search_terms_stage2.json`. Repeat the steps with limits 100, 100 and 50 into `raw_results_stage2/`. Remove duplicates across both passes (`--input-dir` can be repeated) and process only the new papers. Add a third pass only for a clear hole.

## What each summary agent gets

The paper's `.md` path, the focus text, and the output path `$OUT/summaries/<paper_id>.md`. Use a mid-size model, not the smallest one, because people read these. It writes:

- title, authors, year, source, URL, and a 2 to 3 sentence summary
- key findings, method, limitations
- **Relevance: N/10** with the reason, tied to the focus
- 2 or 3 exact quotes with section numbers
- for forum posts: the main objections and extensions in the comments, and who made them

It keeps "the authors claim" apart from what is shown. For papers over 50 pages it works in parts of about 20 pages.

## Result

- `catalog.md` rebuilt over everything
- `references.bib`: `uv run $S/generate_bib.py --papers $OUT/<merged>.json --output $OUT/references.bib`
- `top_10_report.md`: the field in one paragraph, then the ten papers with a link, why each matters and what to take from it, then what is still missing

These summaries are for choosing what to read. Do not argue from a paper that nobody has read in full. If the project has its own way to add papers to its library, use that for the ones worth keeping.
