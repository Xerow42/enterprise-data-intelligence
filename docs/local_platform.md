# Local retail platform

## Architecture decision

Run Spark locally for parsing, joins and aggregation. Preserve the raw files alongside a UTC batch manifest. Publish Silver, Gold and rejects as typed Parquet so a reporting tool can read the results directly. Linux and macOS write native Spark Parquet. Each small local table is coalesced to one part and published using its stable filename. Windows writes the same file with PyArrow in groups of up to 2,048 rows. This keeps the local publication path portable on a Windows installation without a native Hadoop writer. A single local writer limits throughput. A cloud deployment will need distributed output and an object-store commit protocol.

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

Each approved question refers to a document, a named section, and a verbatim excerpt. The loader verifies that the excerpt occurs in the named section. A unique match returns that excerpt and the section reference. Accent, case, whitespace and ordinary punctuation differences are normalized. A different location, a negation or an unseen question generally has no match. Competing sources for an identical question or a withdrawn passage yield an abstention. This reviewed lookup is the default answer path. The optional local model uses retrieval and source-checked quotations for every question when configured. Numerical sales questions belong to Gold.

## Current portfolio milestones

The [reporting guide](retail_reporting.md) covers the portable Power BI project, dimensional model and optional forecast. The [API and dashboard](../README.md#local-dashboard-and-api) provide an integrated local demo. The [assistant evaluation](document_evaluation.md) records the local model and its limitations. The [cloud guide](../cloud/README.md) distinguishes the tested local components from the live provider evidence still required. Power BI Desktop rendering and export, plus the controlled S3 and Azure demonstration, remain open.
