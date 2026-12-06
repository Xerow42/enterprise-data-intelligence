# Local assistant evaluation

The local service retrieves up to four keyword-ranked sections. With no model configured, thirteen reviewed question formulations use a verified quote directly. With Ollama configured, all formulations go through retrieval and the model on loopback. The model selects a passage and a quotation; the API verifies the quotation before returning a link to the immutable source. The default configuration works offline without model weights.

## Reproduce the model evaluation

Start a local Ollama server and install the model with `ollama pull qwen2.5:1.5b`. This downloads about 1 GB once. In PowerShell set `$env:NORTHSTAR_OLLAMA_MODEL = "qwen2.5:1.5b"` for the API or evaluator process. With the project environment activated, run:

```shell
python -m scripts.evaluate_reports --model
python -m scripts.evaluate_reports --model --holdout
```

Each CSV fixes the expected section and a required phrase or specifies abstention. A correct answer must quote the source, match the expected section and contain the expected information. An abstention is correct only when the expected source is blank. The benchmark contains 12 supported and eight unsupported questions in each set. Its results describe these two synthetic reports.

On the historical implementation, the first development run recorded the following results. Initially, 15 of 20 decisions were correct. The model sometimes quoted Lille when asked about another location, a software package, a schedule or headcount. After adding scope checks, a separate set scored 19/20 on first use. The remaining error quoted a job title when asked for the employee's name. Personal identification requests now abstain outside reviewed evidence. Once used to improve a rule, a test set is a regression set. Future generalization needs new reports and independent questions.

The [recorded evaluation](evaluation_results.json) contains the final question-level outcomes and measured elapsed times. The model ran on a Linux CPU using four inference threads, 2,048 tokens of context and temperature zero. Exact text occurrence cannot guarantee that a passage answers every implication of a question. A conservative scope check may also reject a supported paraphrase.
