# AI PLC-code benchmark

Can AI assistants write PLC code that survives a jammed box or an e-stop? This folder lets anyone check, with the same prompts and the same tests.

## How to run a round

1. Open `tasks/cell01_spec.md` and `tasks/cell01_operator.md`. Paste the text below the line into each AI assistant **unchanged**, in a new chat.
2. Save each answer as `submissions/<model>/<task>.st`, e.g. `submissions/gpt-5.5/cell01_spec.st`. Paste the answer as it came; code fences are removed automatically. Don't fix anything.
3. To measure consistency, ask the same prompt 5 times in fresh chats and save `cell01_spec.1.st` … `cell01_spec.5.st`.
4. Run `python bench/run_bench.py`. It writes `scoreboard.md` and `scoreboard.csv`.

## Rules for publishing results

- Record the model name, version and date for every submission.
- Publish all answers, including the failures, so anyone can re-run them.
- It's one cell and four tests: call it a small benchmark, not a ranking of models.
- "Doesn't load" means the program uses something the interpreter doesn't support yet or has a syntax error; check which before blaming the model.
