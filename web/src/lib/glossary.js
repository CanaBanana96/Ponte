/* Every abbreviation and term of art the screen uses, explained once.
   full = what it stands for, what = a plain definition, here = what it does in Ponte. */
export const GLOSSARY = {
  CSAT: { full: "Customer satisfaction score", what: "A customer's rating of the help they got, from 1 (bad) to 5 (good).", here: "One survey answer per closed ticket; averaged to show whether the desk fixes problems." },
  SLA: { full: "Service level agreement", what: "A promised time limit for answering or solving a customer's request.", here: "Target hours for a first reply and a resolution, by channel and priority." },
  ETL: { full: "Extract, transform, load", what: "Copying data out of its sources, cleaning it, and loading it into one place.", here: "Moves orders, reviews, tickets and surveys into the PostgreSQL warehouse, with checks." },
  RAG: { full: "Retrieval-augmented generation", what: "Finding the relevant text first, then having the language model answer only from it.", here: "Answers come from retrieved reviews and handbook clauses, each one cited." },
  NL2SQL: { full: "Natural language to SQL", what: "Turning a question in plain English into a database query.", here: "A typed question becomes one checked, read-only query on the warehouse." },
  SQL: { full: "Structured Query Language", what: "The standard language for asking a database for rows and totals.", here: "Every number on screen comes from a SQL query on approved warehouse views." },
  BM25: { full: "Best Match 25", what: "A keyword search score: passages sharing rare words with the question rank higher.", here: "Catches exact terms such as Procon or a clause number that meaning alone misses." },
  RRF: { full: "Reciprocal rank fusion", what: "A way to merge two ranked lists into one, using each item's position.", here: "Combines the meaning ranking and the keyword ranking of handbook chunks." },
  MMR: { full: "Maximal marginal relevance", what: "Re-orders results so they are relevant and also different from each other.", here: "Tested on reviews and rejected: variety pushed on-topic reviews out of the top 5." },
  MRR: { full: "Mean reciprocal rank", what: "A score from 0 to 1 for how near the top the first correct result lands.", here: "MRR@10 looks at the top 10 handbook results; 1.0 means the right clause came first." },
  "recall@5": { full: "Recall at 5", what: "The share of all correct passages that appear in the top 5 results.", here: "How many of a question's answer-key clauses come back in the top 5." },
  "P@5": { full: "Precision at 5", what: "The share of the top 5 results that are actually relevant.", here: "How many of the 5 retrieved reviews match the question's star rating and theme." },
  "hit@5": { full: "Hit rate at 5", what: "The share of questions with at least one correct passage in the top 5.", here: "Questions where at least one answer-key clause came back." },
  PCA: { full: "Principal component analysis", what: "A method that squeezes many numbers per item into fewer, keeping the main differences.", here: "First step of the chunk map: 384 numbers per chunk reduced to 50." },
  "t-SNE": { full: "t-distributed stochastic neighbour embedding", what: "A method that draws similar items close together on a flat map.", here: "Second step of the chunk map: places every chunk as a dot in 2D." },
  LLM: { full: "Large language model", what: "A program trained on a great deal of text that reads and writes language.", here: "Llama 3.2, run locally, writes the answers and reply drafts." },
  BRL: { full: "Brazilian real (R$)", what: "The currency of Brazil.", here: "All prices, freight and payments stay in reais; nothing is converted." },
  UF: { full: "Unidade Federativa (Brazilian state)", what: "One of Brazil's 26 states or the Federal District, written as a two-letter code.", here: "Codes such as SP, RJ and AL place each customer on the map." },
  "state codes": { full: "Brazilian state codes", what: "Two-letter codes for Brazil's states, such as SP for São Paulo.", here: "Used to group late deliveries and reviews by customer state." },
  KPI: { full: "Key performance indicator", what: "A number a business tracks to judge how well it is doing.", here: "Late-delivery share, review score, first-reply time and CSAT." },
  CSV: { full: "Comma-separated values", what: "A plain text file holding a table, one row per line.", here: "Survey answers and service targets arrive as CSV files." },
  JSON: { full: "JavaScript Object Notation", what: "A text format for structured data with named fields.", here: "The format of the stored documents and of everything the screen receives." },
  API: { full: "Application programming interface", what: "A set of addresses one program calls to get data from another.", here: "The screen asks the Ponte service for every count, answer and example." },
  SSE: { full: "Server-sent events", what: "A way for a server to send results to the browser piece by piece.", here: "Answers appear word by word and the ETL log line by line." },
  PII: { full: "Personally identifiable information", what: "Data that could identify a real person, such as a name or address.", here: "The Olist data is anonymised; customers appear only as coded IDs." },
  LGPD: { full: "Lei Geral de Proteção de Dados", what: "Brazil's general data protection law, which gives people the right to see, correct and delete their personal data.", here: "Handbook document AP sets the deadlines the copilot quotes for data requests (AP-3.1)." },
  Pix: { full: "Pix (instant payment)", what: "Brazil's instant bank payment system, run by the central bank.", here: "Confirmed within 30 minutes and refunded to the paying Pix key (BP-2.1, BP-4.1)." },
  boleto: { full: "Boleto bancário", what: "A Brazilian bank payment slip paid at a bank, an ATM or in a banking app.", here: "Confirmed 1 to 3 business days after it is paid; refunded by bank transfer (BP-2.1, BP-4.1)." },
  "nota fiscal": { full: "Nota fiscal eletrônica", what: "The Brazilian electronic invoice a seller issues for every sale.", here: "Downloaded from the order page after dispatch; the seller corrects a wrong one (BP-6.1)." },
  Procon: { full: "Procon (consumer protection agency)", what: "Brazil's state consumer-protection offices, where customers file complaints against companies.", here: "A ticket that mentions Procon is treated as a priority by the copilot." },
  "SHA-256": { full: "Secure Hash Algorithm, 256-bit", what: "A fingerprint of a file: any change to the file changes the fingerprint.", here: "Tells the ETL whether a CSV file changed, and proves the question set was frozen." },
  MongoDB: { full: "MongoDB (document database)", what: "A database that stores each record as a flexible document with nested parts.", here: "Holds reviews, support conversations, the handbook and the finished chunks." },
  MySQL: { full: "MySQL (relational database)", what: "A database that stores data in linked tables of rows and columns.", here: "The source system: marketplace orders and the support desk." },
  PostgreSQL: { full: "PostgreSQL (relational database)", what: "A relational database well suited to analysis and reporting.", here: "Holds the staging tables and the warehouse that every chart reads." },
  Ollama: { full: "Ollama (local model runner)", what: "A program that runs language models on your own computer.", here: "Runs Llama on this laptop, so no data leaves the machine." },
  Llama: { full: "Llama 3.2 (language model)", what: "An open language model from Meta that reads and writes text.", here: "Writes answers and reply drafts from the evidence it is handed." },
  token: { full: "Token", what: "A word or piece of a word; language models count text in tokens.", here: "The embedding model reads at most 128 tokens of a chunk." },
  chunk: { full: "Chunk", what: "A short piece of a longer document, small enough to be searched on its own.", here: "A review, a first ticket message, or a piece of the handbook." },
  embedding: { full: "Embedding", what: "A list of numbers that stands for the meaning of a text.", here: "Each chunk and question becomes 384 numbers, so they can be compared." },
  vector: { full: "Vector", what: "A list of numbers; here, the numbers that stand for a text's meaning.", here: "Each chunk is stored with its 384-number vector for meaning search." },
  cosine: { full: "Cosine similarity", what: "A score for how alike two embeddings are; 1 means the same direction.", here: "Ranks chunks against the question; under 0.42 on the handbook, Ponte declines." },
  "top-k": { full: "Top k", what: "Keeping only the k best-ranked results, for example the top 5.", here: "The model is handed the top 5 reviews or handbook sections." },
  overlap: { full: "Overlap", what: "Text repeated at the start of a chunk from the end of the one before.", here: "Strategy B repeats 20 tokens between windows so a sentence is not lost at an edge." },
  watermark: { full: "Watermark", what: "A saved marker of the newest change already loaded.", here: "Lets each ETL run read only rows changed since the last successful run." },
  quarantine: { full: "Quarantine", what: "A holding table for rows that failed a quality rule.", here: "Bad rows are kept with the rule they broke, not silently dropped." },
  reconciliation: { full: "Reconciliation", what: "Checking that counts and totals match between source and destination.", here: "17 checks on row counts and money totals before a run is committed." },
  staging: { full: "Staging", what: "A landing area where cleaned data waits before the final tables.", here: "PostgreSQL tables that hold checked rows, one table per source." },
  upsert: { full: "Upsert (update or insert)", what: "Insert a row if it is new; update it if it already exists.", here: "Lets an ETL run repeat safely without creating duplicates." },
  "fact table": { full: "Fact table", what: "A warehouse table with one row per event, such as an item sold.", here: "Four of them: order items, reviews, tickets and surveys." },
  dimension: { full: "Dimension table", what: "A warehouse table that describes who, what, where or when for a fact.", here: "Customer, product, seller, agent, order and date tables the facts point to." },
  "star schema": { full: "Star schema", what: "A warehouse layout: fact tables in the middle, descriptive tables around them.", here: "The layout of the PostgreSQL warehouse behind every chart." },
  view: { full: "Database view", what: "A saved query that behaves like a table.", here: "Questions may only read approved analytics views, never raw tables." },
  abstention: { full: "Abstention", what: "Declining to answer when the evidence is not good enough.", here: "Ponte refuses instead of guessing when no passage matches well." },
  citation: { full: "Citation", what: "A pointer from a sentence to the source that supports it.", here: "Every claim carries a review or clause ID, checked after writing." },
  router: { full: "Router", what: "The step that decides which tool should handle a question.", here: "Sends counting questions to SQL and policy or review questions to text search." },
  "written reviews": { full: "Written reviews", what: "Reviews where the customer typed a comment, not only a star score.", here: "Fewer than half of reviews have text. The sentiment shares are a percentage of these, so their count is the sample size." },
  "small sample": { full: "Small sample", what: "Too few cases for a percentage to be steady: one more review would move it noticeably.", here: "Flagged under 100 rows. A group of 29 written reviews moves by about 3 points with each review." },
  sentiment: { full: "Sentiment (text model)", what: "Whether the words of a review read as negative, neutral or positive, judged by a small text model.", here: "Separate from the star score. The model learned from star ratings, so it is a proxy; it is most useful inside one star tier, where the score is fixed." },
  "aspect family": { full: "Aspect family", what: "A group of related aspects: delivery, product, price and value, seller and support, recommendation, or a general opinion.", here: "The bar under \"What they talk about\" shows the share of written reviews that mention each family. A review can mention several." },
  aspect: { full: "Review aspect", what: "One thing a review talks about, such as late delivery, product quality or the price.", here: "Found by word rules on the Portuguese text, not by a model, so every count can be traced to the words. Positive and negative come from the text model." },
  "tier scope": { full: "Tier scope", what: "Limiting a question to the reviews of one star rating.", here: "Chosen with the star tabs. Applies to review questions and review numbers; tickets, payments and the handbook ignore it." },
  guard: { full: "Guard", what: "An automatic check that blocks or flags unsafe or unsupported output.", here: "Checks requests, generated SQL, citations and reply drafts." },  parsing: { full: "Parsing", what: "Reading raw text and turning it into named parts a program can use.", here: "Each handbook file becomes a document, its sections, its clauses and its table rows." },
  "front matter": { full: "Front matter", what: "A short block of labelled facts at the top of a text file, before the text itself.", here: "The lines between the --- marks: document ID, title, version and where the text came from." },
  clause: { full: "Clause", what: "One numbered rule in a policy document.", here: "IDs such as MI-3.1. A clause is a rule, an exception or an example, and answers cite it by ID." },
  "table row chunk": { full: "Table row chunk", what: "One row of a table, stored as its own searchable piece of text.", here: "Strategy D rewrites each row as a sentence with its column headers, with an ID such as RC-4.1#r4." },
  "small-to-big": { full: "Small-to-big retrieval", what: "Searching with small pieces, then handing over the larger text each piece came from.", here: "A clause or table row is matched; the model receives its whole section, so a rule arrives with its exception." },
  "token budget": { full: "Token budget", what: "A limit, set on purpose, on how long a piece of text may be.", here: "Clause and table-row chunks may not exceed 120 tokens; the index build stops if one does." },
  truncation: { full: "Truncation", what: "Cutting a text off at a length limit and ignoring the rest.", here: "The embedding model reads 128 tokens. A longer chunk loses its end, without any warning." },
  "overlap window": { full: "Overlap window", what: "A fixed-length slice of text that starts before the previous slice has ended.", here: "Strategy B: 100-token windows that start every 80 tokens, so 20 tokens repeat." },
  "fused rank": { full: "Fused rank", what: "An item's position after two ranked lists have been merged into one.", here: "The meaning ranking and the keyword ranking are merged with reciprocal rank fusion (RRF)." },
  benchmark: { full: "Benchmark", what: "A stated target a number is judged against, such as at most 5% of orders late.", here: "Each scorecard KPI has one; the dot on the tile shows whether the KPI meets it." },
  "recommend rate": { full: "Recommend rate", what: "Of the reviews that talk about recommending or buying again, the share that say they would.", here: "Found by word rules on the review text (the recommendation aspects), not by the star rating." },
  "negative review share": { full: "Negative review share", what: "The share of reviews that give 1 or 2 stars out of 5.", here: "Counted over every review, written or not; the benchmark is at most 1 review in 10." },
  "data flow": { full: "Data flow", what: "The path data takes from where it is created to where it is used.", here: "MySQL, MongoDB and CSV files, through ETL into the warehouse, and from there into the search index." },
  chunking: { full: "Chunking", what: "Cutting long documents into small pieces that can be searched one by one.", here: "The handbook was cut five ways (A to E) and the cuts were tested; live, Ponte matches on C or D and returns E." },
  evaluation: { full: "Evaluation", what: "Measuring how well a system works on questions whose right answers are known in advance.", here: "60 questions with answer keys, frozen before tuning; scores are reported on the questions kept aside." },
  "search index": { full: "Search index", what: "A store of pieces of text, each kept with what it means, so the closest ones can be found quickly.", here: "All chunks with their embeddings: reviews, first ticket messages and the handbook cut four ways." },
  baseline: { full: "Baseline", what: "A simple version used as a point of comparison for better ones.", here: "Strategy A (whole sections) and B (fixed windows) were tested to show why the clause cut wins; they are not used live." },
  "held-out": { full: "Held-out questions", what: "Test questions kept aside and not looked at while settings are chosen.", here: "The scores on screen are on these questions, so they were not tuned to look good." },
};

/* Other spellings that point at an entry above. */
export const ALIASES = {
  "NL-to-SQL": "NL2SQL",
  "R$": "BRL",
  "MRR@10": "MRR",
  "Recall@5": "recall@5",
  "Precision@5": "P@5",
  "precision@5": "P@5",
  "Hit rate": "hit@5",
  abstain: "abstention",
  aspects: "aspect",
  "aspect families": "aspect family",
  abstains: "abstention",
  embeddings: "embedding",
  embed: "embedding",
  vectors: "vector",
  chunks: "chunk",
  tokens: "token",
  watermarks: "watermark",
  quarantined: "quarantine",
  reconcile: "reconciliation",
  upserts: "upsert",
  dimensions: "dimension",
  citations: "citation",
  guards: "guard",
  views: "view",
  "star tier": "tier scope",
  parsed: "parsing",
  Parsing: "parsing",
  clauses: "clause",
  "table row": "table row chunk",
  "table rows": "table row chunk",
  "Small-to-big": "small-to-big",
  "small to big": "small-to-big",
  "Small to big": "small-to-big",
  Truncation: "truncation",
  "fused ranking": "fused rank",
  benchmarks: "benchmark",
  "Recommend rate": "recommend rate",
  "Negative review share": "negative review share",
  "Data flow": "data flow",
  Chunking: "chunking",
  Evaluation: "evaluation",
  "search indexes": "search index",
  baselines: "baseline",
  "Held-out": "held-out",
};

export const lookup = (key) => {
  if (!key) return null;
  const k = String(key);
  if (GLOSSARY[k]) return { key: k, ...GLOSSARY[k] };
  if (ALIASES[k]) return { key: ALIASES[k], ...GLOSSARY[ALIASES[k]] };
  const lower = k.toLowerCase();
  const hit = Object.keys(GLOSSARY).find((g) => g.toLowerCase() === lower) || ALIASES[lower];
  return hit ? { key: hit, ...GLOSSARY[hit] } : null;
};

/* A spelling is an abbreviation or a name (matched exactly) when it has a capital, a digit or a symbol;
   an ordinary word (matched in any case) otherwise. */
const isExact = (spelling) => /[A-Z0-9@$]/.test(spelling);
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const edge = (spelling, side) => (/\w/.test(side === "start" ? spelling[0] : spelling[spelling.length - 1]) ? "\\b" : "");

/* Every spelling with its entry, longest first so "fact table" wins over a shorter word inside it. */
export const SPELLINGS = [...Object.keys(GLOSSARY).filter((k) => k !== "state codes").map((k) => [k, k]), ...Object.entries(ALIASES)]
  .sort((a, b) => b[0].length - a[0].length)
  .map(([spelling, key]) => ({ spelling, key, exact: isExact(spelling), source: `${edge(spelling, "start")}${escape(spelling)}${edge(spelling, "end")}` }));

/* Find the first occurrence of each glossary entry in a string.
   Returns [{ start, end, key }] in reading order, never overlapping. `skip` is a Set of entry keys to leave alone.
   anyCase also matches abbreviations in lower case, for column names such as avg_csat. */
export function findTerms(text, { skip, anyCase = false } = {}) {
  const found = [];
  const taken = new Set(skip || []);
  for (const s of SPELLINGS) {
    if (taken.has(s.key)) continue;
    const m = new RegExp(s.source, s.exact && !anyCase ? "" : "i").exec(text);
    if (!m) continue;
    const start = m.index, end = start + m[0].length;
    if (found.some((f) => start < f.end && end > f.start)) continue;
    found.push({ start, end, key: s.key });
    taken.add(s.key);
  }
  return found.sort((a, b) => a.start - b.start);
}

/* The glossary page groups the entries under five headings. */
export const GROUPS = [
  { key: "business", title: "Business & customer experience", keys: ["CSAT", "SLA", "KPI", "benchmark", "recommend rate", "negative review share", "written reviews", "sentiment", "aspect", "aspect family", "tier scope", "BRL", "UF", "state codes", "LGPD", "Pix", "boleto", "nota fiscal", "Procon"] },
  { key: "data", title: "Data & databases", keys: ["data flow", "ETL", "SQL", "NL2SQL", "MySQL", "MongoDB", "PostgreSQL", "CSV", "JSON", "API", "SSE", "PII", "SHA-256", "staging", "star schema", "fact table", "dimension", "view", "watermark", "quarantine", "reconciliation", "upsert", "parsing", "front matter"] },
  { key: "search", title: "Search & RAG", keys: ["RAG", "chunking", "chunk", "clause", "table row chunk", "small-to-big", "token budget", "truncation", "overlap", "overlap window", "search index", "embedding", "vector", "cosine", "BM25", "RRF", "fused rank", "MMR", "top-k", "PCA", "t-SNE", "router", "citation", "abstention", "guard"] },
  { key: "models", title: "Language models", keys: ["LLM", "Llama", "Ollama", "token"] },
  { key: "metrics", title: "Metrics & evaluation", keys: ["evaluation", "recall@5", "P@5", "hit@5", "MRR", "baseline", "held-out", "small sample"] },
];

/* Where each entry shows up. Found by searching each act's source and wording once, then checked by hand
   (answers written at run time, such as policy drafts, add a few the search cannot see). */
export const APPEARS = {
  CSAT: ["market", "desk", "engine"], SLA: ["desk", "engine"], ETL: ["opening", "engine"], RAG: ["opening", "voice", "engine"], NL2SQL: ["market"],
  SQL: ["opening", "market", "voice", "engine"], BM25: ["engine"], RRF: ["engine"], MMR: ["engine"], MRR: ["engine"], "recall@5": ["engine"],
  "P@5": ["engine"], "hit@5": ["engine"], PCA: ["voice", "engine"], "t-SNE": ["voice", "engine"], LLM: ["voice", "copilot", "engine"],
  BRL: ["copilot", "engine"], UF: ["market"], "state codes": ["market", "engine"], KPI: ["market"], CSV: ["opening", "engine"], JSON: ["engine"],
  API: ["market", "engine"], SSE: ["voice", "engine"], PII: ["engine"], LGPD: ["voice", "copilot"], Pix: ["voice", "copilot"], boleto: ["voice", "copilot"],
  "nota fiscal": ["voice", "copilot"], Procon: ["copilot", "engine"], "SHA-256": ["engine"], MongoDB: ["opening", "engine"], MySQL: ["opening", "engine"],
  PostgreSQL: ["opening", "engine"], Ollama: ["market", "voice", "copilot"], Llama: ["market", "voice", "copilot", "engine"], token: ["engine"],
  chunk: ["voice", "copilot", "engine"], embedding: ["voice", "engine"], vector: ["voice", "engine"], cosine: ["voice", "engine"], "top-k": ["voice", "engine"],
  overlap: ["engine"], watermark: ["engine"], quarantine: ["engine"], reconciliation: ["engine"], staging: ["engine"], upsert: ["engine"],
  "fact table": ["engine"], dimension: ["engine"], "star schema": ["engine"], view: ["market", "engine"], abstention: ["voice", "engine"],
  citation: ["market", "voice", "copilot", "engine"], router: ["voice", "engine"], "written reviews": ["market", "voice"], "small sample": ["market", "voice"],
  sentiment: ["market", "voice"], "aspect family": ["voice"], aspect: ["market", "voice"], "tier scope": ["voice"], guard: ["market", "copilot"],
  parsing: ["engine"], "front matter": ["engine"], clause: ["voice", "copilot", "engine"], "table row chunk": ["engine"], "small-to-big": ["engine"],
  "token budget": ["engine"], truncation: ["engine"], "overlap window": ["engine"], "fused rank": ["engine"], benchmark: ["market"],
  "recommend rate": ["market"], "negative review share": ["market"], "data flow": ["engine"], chunking: ["engine"], evaluation: ["engine"],
  "search index": ["engine"], baseline: ["engine"], "held-out": ["voice", "engine"],
};

/* The few terms each screen underlines on first view; every other term reads as plain text there.
   Inside an opened "More detail" every term is underlined. */
export const TERMS_SHOWN = {
  opening: [],
  source: ["MySQL", "MongoDB", "CSV"],
  clean: ["quarantine", "PostgreSQL"],
  read: ["clause"],
  market: [],
  voice: ["citation"],
  desk: ["SLA"],
  copilot: ["clause", "citation"],
  close: [],
  glossary: [],
};

/* APPEARS was written when the engine room was one screen; it now spans chapters 1 to 3. */
const SOURCE_TERMS = ["MySQL", "MongoDB", "PostgreSQL", "CSV", "JSON", "API", "data flow", "PII", "state codes", "SSE", "SHA-256"];
export const chaptersFor = (key) => {
  const group = GROUPS.find((g) => g.keys.includes(key))?.key;
  const engine = SOURCE_TERMS.includes(key) ? "source" : group === "data" ? "clean" : "read";
  return [...new Set((APPEARS[key] || []).map((id) => (id === "engine" ? engine : id)))];
};
