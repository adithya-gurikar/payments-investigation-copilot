# Payments Investigation Copilot

An AI agent that helps investigate suspicious card transactions. It connects through MCP servers to a PostgreSQL data warehouse and a fraud-scoring model, with safeguards such as read-only access, data masking, human approval for actions and an audit log. Project in progress.

![System architecture](docs/images/architecture.png)

This is an educational demo on simulated data, not a production fraud system.

## Status

The database, access roles and ETL are built. The fraud model, MCP servers, agent
and evaluation are planned. See the [roadmap](planning/ROADMAP.md).

## Setup

Needs Docker, Python 3.12 and a Kaggle API token.

```sh
make setup
cp .env.example .env    # then replace every "change-me" and add the Kaggle token
make up                 # start PostgreSQL
make download           # fetch the dataset
make etl                # load the warehouse
```

## Layout

```text
payments-investigation-copilot/
├── planning/              # roadmap and one plan per step
├── docs/images/           # diagrams
├── docker-compose.yml     # PostgreSQL
├── Makefile               # shortcuts for setup, database, ETL and tests
├── scripts/
│   ├── download_data.py
│   ├── inspect_data.py
│   └── etl/               # extract, clean, validate, transform, load, export
├── sql/
│   ├── init/              # schema, masked views, roles
│   └── analytics/         # planned: example queries
├── tests/
├── model/                 # planned: features, training, evaluation, SHAP
├── mcp_servers/           # planned: warehouse_mcp, scoring_mcp
├── governance/            # planned: SQL validator, masking, audit, approvals
├── agent/                 # planned: the investigation agent
└── eval/                  # planned: test cases, injection suite, grader
```

`data/` is created locally and never committed.

## License

The code is under the [MIT License](LICENSE). The dataset is not included or
covered by it; see its
[Kaggle page](https://www.kaggle.com/datasets/kartik2112/fraud-detection) for terms.
