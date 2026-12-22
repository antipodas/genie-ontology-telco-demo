# Unity Ontology for beginners

No Databricks experience needed. This guide explains what the demo does, what you see on each screen and how to explain it to someone else in a minute.

## The one-minute version

Ask an AI "what was our churn last year?" and it will happily write SQL and give you a number. The SQL is fine. The number is wrong, because the AI does not know that **your** company only counts customers who left voluntarily, not the ones cut off for not paying.

That knowledge usually lives in people's heads, in a Finance notebook or in a slide. **Unity Ontology** is the place in Databricks where you write it down once, so every AI agent and every dashboard uses the same definition. **Ontology Manager** is the screen where you look after it.

The demo proves it with numbers: the same 15 business questions, asked to four AI agents that see different amounts of context.

| Agent | What it can see | Correct answers |
|---|---|---|
| A | Only the raw tables | 0 of 15 |
| A2 | The raw tables plus every business rule written as text | 11 of 15 |
| B | The certified definitions (metric views) | 15 of 15 |

Writing the rules down helps a lot. Making them the official, certified definition is what gets you to 100 %.

## The words you will hear

| Word | What it means in plain English |
|---|---|
| **Unity Catalog** | The Databricks inventory of all your data: tables, dashboards, notebooks, AI agents. It also decides who can see what. |
| **Table comment** | A short note on a table or column ("amount in euros, VAT excluded"). Useful, but it does not tell you how to calculate a KPI. |
| **Primary and foreign keys** | Labels that say how tables connect ("each invoice line belongs to one customer"). They stop the AI from guessing joins by column name. |
| **Metric view** | The official recipe for a KPI, written once. ARPU, churn and NPS each have one. Anyone who asks for "ARPU" gets the same number. |
| **Certified / deprecated** | A stamp that says "trust this" or "do not use this any more". |
| **Domain** | A business area that groups data and owns it: Finance, Customers, Network. |
| **Page** | A glossary entry: the official meaning of a business word, its synonyms and where the certified number lives. |
| **Snippet (learned knowledge)** | A rule Databricks picked up on its own from your notebooks, queries and dashboards. Nobody had to write it down. |
| **Unity Ontology** | All of the above together: the business context that every AI agent reads. It used to be called Genie Ontology. |
| **Ontology Manager** | The screen to browse, curate and monitor that context (Discover → Ontology). |
| **Genie agent** | An AI assistant that answers questions about a specific set of data. |
| **Genie One** | The company-wide AI assistant that can use everything you have access to. |
| **Benchmark** | A list of questions with the right answers, used to score an agent. |
| **MCP** | A standard way for any AI agent, even outside Databricks, to plug into a tool. Here it lets an external agent read the same business context. |

## What you see, screen by screen

### 1. Ontology Manager: the map of the business

![Ontology Manager showing the Unity Ontology Demo domain with its Finance, Customers and Network subdomains](img/01-ontology-manager-domain.png)

Open **Discover**, click the **Ontology** tab and search for *Unity Ontology Demo*.

- **The circles** are domains. The big one in the middle is the company (Viewo Telecom, a made-up telco). Around it are its three business areas: Finance, Customers and Network.
- **The list next to it** counts what the domain contains: pages, snippets, metric views, agents, certified assets and other assets.
- **The right-hand panel** shows who owns the domain, its description and, once people start asking questions, which content Genie One uses most.

How to explain it: *"This is the map of our business that the AI reads. Each area has an owner and its own definitions."*

### 2. A business area: Finance

![The Finance subdomain with 3 pages, 1 metric view, 1 agent and 5 certified assets](img/02-finance-subdomain.png)

Click a circle to zoom in. Finance has its pages (ARPU, Reporting calendar, Official billing source, plus Regulatory levy planning rates once you do the Import knowledge step, which is why the screenshot shows 4), 1 certified metric view, 1 curated Genie agent and 5 certified assets. Click any of the counters to see the items.

How to explain it: *"Finance owns these definitions. If Finance changes how ARPU is calculated, every agent and dashboard picks it up."*

### 3. A page: what "churn" means here

![The Churn page: domain, owner, synonyms, definition table and the certified source](img/03-churn-page.png)

A page is a glossary entry, written for humans and read by the AI:

- **Synonyms:** people say "attrition" or "customer loss"; the AI knows they mean the same thing.
- **Definition:** which kinds of disconnections count as churn (customers who left) and which do not (non-payment, prepaid to postpaid upgrades, owner changes).
- **Certified source:** where the official number comes from, the metric view `mv_churn`.

How to explain it: *"Without this page, 'churn' means whatever the AI guesses. With it, it means what the business decided."*

### 4. Genie One: the AI uses it

![Genie One answering the churn question after reading the certified metric view and the Churn page](img/04-genie-one-answer.png)

Ask Genie One *"What was Viewo Telecom's average monthly churn rate in 2025?"* and open **Thought process**:

1. It searches the ontology and finds the churn definition.
2. It reads the certified metric view `mv_churn` and the page **Churn (Unity Ontology Demo)**.
3. It runs the SQL and answers **0.65 %**, explaining what counts and what does not, with links to its sources.

How to explain it: *"It did not guess. It looked up our definition first and it shows you where it came from."*

## The five traps in the demo

Each one is a rule you cannot see in the data:

1. **ARPU** (average revenue per line) leaves out phone sales and IoT lines. Naive answer: too high.
2. **Churn** only counts voluntary leavers. Naive answer: too high.
3. **A tax rate for 2024 planning** only lives in a Finance notebook; the rates table only has today's rate. Naive answer: wrong year.
4. **Billing** must come from the official table, not the old SAP extract, which includes VAT, counts one month twice and names every column differently. Naive answer: more than 21 % too high.
5. **NPS** is promoters minus detractors, not an average score. Naive answer: a completely different number.

## What else is available

- **Review queue** (in Ontology Manager): Genie suggests improvements, such as assets that belong in a domain. A person accepts or rejects them.
- **Health metrics:** how often Genie One looked up a domain and how often it actually used it in an answer. Looked up a lot but rarely used means the definitions need work.
- **Import knowledge:** turn a document into pages in one go. The demo includes one ([docs/import/levy_planning_rates.md](import/levy_planning_rates.md)) to show how a rule hidden in a notebook becomes an official definition.
- **Learned knowledge:** Databricks reads your notebooks, saved queries and dashboards and learns rules from them by itself. This runs in the background and can take until the next day for brand-new assets. If the demo is tomorrow, deploy today.
- **MCP:** `python3 scripts/ontology_mcp_demo.py --profile <profile>` shows an external agent asking the ontology "how is churn calculated?" and getting the same page Genie One uses.
- **Ontology Explorer app (optional):** `bash deploy.sh <profile> --with-app` adds a small app with the customer → line → cell → incident graph. The ontology says *what* counts as a critical incident; the graph shows *who* it affects.

![The optional Ontology Explorer app: a critical incident, the cell it hit and the enterprise customers behind it](img/05-explorer-instance-graph.png)

## When you are done

Run `./cleanup.sh <profile> --dry-run` to see what the demo left in your workspace, and `./cleanup.sh <profile>` to delete it. The only piece that costs money while nobody uses it is the optional Explorer app; the rest costs nothing until someone asks a question (then the SQL warehouse runs for a few minutes and stops by itself).

## Questions people ask

**Is this a separate tool I have to keep in sync?** No. It is all in Unity Catalog, next to the data, with the same permissions.

**Do I have to write everything by hand?** No. The learned knowledge comes for free from what your teams already built. You only model what matters most, and Ontology Manager tells you where to start.

**Can my own agents use it?** Yes, through MCP. Every call runs with the permissions of whoever is asking.

**What if two teams define "churn" differently?** Each definition lives in its own domain with an owner, and certification says which source to trust. If the AI still cannot tell, it asks.

**Is the data real?** No. Viewo Telecom is fictional and every number is synthetic.
