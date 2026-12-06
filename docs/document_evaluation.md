# Local assistant evaluation

The local service retrieves up to four keyword-ranked sections. With no model configured, thirteen reviewed question formulations use a verified quote directly. With Ollama configured, all formulations go through retrieval and the model on loopback. The model selects a passage and a quotation; the API verifies the quotation before returning a link to the immutable source. The default configuration works offline without model weights.

## Reproduce the model evaluation

Start a local Ollama server and install the model with `ollama pull qwen2.5:1.5b`. This downloads about 1 GB once. In PowerShell set `$env:NORTHSTAR_OLLAMA_MODEL = "qwen2.5:1.5b"` for the API or evaluator process. With the project environment activated, run:

```shell
python -m scripts.evaluate_reports --model
python -m scripts.evaluate_reports --model --holdout
```

Each CSV fixes the expected section and a required phrase or specifies abstention. A correct answer must quote the source, match the expected section and contain the expected information. An abstention is correct only when the expected source is blank. The evaluator stops on a model outage so that unavailable inference cannot earn a correct abstention. The benchmark contains 12 supported and eight unsupported questions in each set. Its results describe these two synthetic reports.

The implementation tested on December 6 routed every model-enabled question through retrieval. Qwen2.5 1.5B scored 18/20 on the development set and 20/20 on the separate regression set. Both sets have been used before, so neither measures generalization to new documents. Running the reviewed lookup with no model scored 12/20 and 8/20 respectively.

The [question-level results](evaluation_results.json) include citations, abstentions, correctness and elapsed time. The model ran locally on CPU with four inference threads, a 2,048-token context and temperature zero. Compare each quotation with its question as well as with its source.
