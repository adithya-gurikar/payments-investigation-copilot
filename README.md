# Payments Investigation Copilot

An AI agent that helps investigate suspicious card transactions. It connects through MCP servers to a PostgreSQL data warehouse and a fraud-scoring model, with safeguards such as read-only access, data masking, human approval for actions and an audit log. Project in progress.

payments-investigation-copilot/
├── README.md
├── CLAUDE.md                  # instructions Claude Code reads every session
├── .gitignore
├── .env.example               # placeholders only; real .env is git-ignored
├── docker-compose.yml         # Postgres
├── Makefile                   # make up / etl / test shortcuts
├── requirements.txt
├── docs/
│   ├── PROJECT_GUIDE.md       # the Markdown guide
│   ├── images/                # architecture.png, sequence.png
│   └── Payments_Investigation_Copilot_Project_Guide.pdf
├── data/                      # git-ignored (raw CSVs)
├── scripts/                   # download_data.py, inspect_data.py
├── sql/
│   ├── init/                  # 01_schema.sql, 02_views.sql, 03_roles.sh
│   └── analytics/             # example queries
├── etl/                       # extract, clean, validate, load
├── model/                     # features, training, evaluation, SHAP
├── mcp_servers/
│   ├── warehouse_mcp/
│   └── scoring_mcp/
├── governance/                # SQL validator, masking, audit, approvals
├── agent/                     # the investigation agent
├── eval/                      # test cases, injection suite, grader
└── tests/