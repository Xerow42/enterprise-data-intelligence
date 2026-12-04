# Local retail platform

## Architecture decision

Run Spark locally for parsing, joins and aggregation. Preserve the raw files alongside a UTC batch manifest. Publish Silver, Gold and rejects as typed Parquet so a reporting tool can read the results directly. The local writer uses Arrow in groups of up to 2,048 rows pulled from Spark partitions. This keeps the local publication path portable on a Windows installation without a native Hadoop writer. A single local writer limits throughput. A cloud deployment will need distributed output and an object-store commit protocol.

The versioned batch identifier is a SHA-256 hash of the rule version and the input file hashes, including report filenames and content. It applies to a full snapshot. The process builds a complete temporary directory on the destination filesystem, reconciles accepted and rejected counts, writes its manifest, then renames the directory into place. Competing writers accept the already published copy after checking its hashes. A failed build publishes no partial batch. Following a forced process termination, a leftover `.staging-*` directory is outside the batch namespace. Consumers open a batch by its identifier and manifest.

## Users and acceptance

| User | Need | Evidence available in this milestone |
| --- | --- | --- |
| Data engineer | Load the approved local fixtures and replay a batch safely (F01) | One command copies two CSV files and reports, records fingerprints and reuses unchanged input. |
| Analyst | Read trusted monthly sales (F02) | Gold Parquet contains dates, exact decimal amounts and counts. The reference totals are checked in tests. |
| Data engineer | Trace rejected records (F03) | Reject files preserve source values and reasons. Input counts reconcile with accepted and rejected counts. |
| Store manager | Get an explicit answer when an operations report offers no evidence (F06) | A question with missing or ambiguous evidence returns an explicit abstention and no citations. |
| Reviewer | Reproduce the checks on the repository (F10) | A GitHub Actions workflow executes the same suite on pull requests and on main. |

All included sales and operations reports were written as fictional project fixtures. They contain no external dataset or customer records. A future external dataset needs a documented license and provenance before import.

## Evidence rules for documents

Each approved question refers to a document, a named section, and a verbatim excerpt. The loader verifies that the excerpt occurs in the named section. A unique match returns that excerpt and the section reference. Accent, case, whitespace and ordinary punctuation differences are normalized. A different location, a negation or an unseen question generally has no match. Competing sources for an identical question or a withdrawn passage yield an abstention. This is a conservative local pilot; open-ended retrieval, an LLM and the broader RAG evaluation remain on the backlog. Numerical sales questions belong to Gold.

## Remaining scope for the first portfolio release

1. Build the Power BI model and report with region, category and date filters (F04).
2. Extend report retrieval to open-ended questions, citations and a reviewed evaluation set (F05).
3. Serve approved metrics and document answers through FastAPI, and connect the React interface (F07–F08).
4. Demonstrate a controlled S3 upload and an Azure data job, record sanitized evidence, and remove billable resources (F09).
5. Extend the retail model to products, stores, returns and inventory; record the data source policy, performance results and demo instructions as the scope grows.
