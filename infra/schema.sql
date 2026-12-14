-- n8n keeps its own database next to the inbox tables.
CREATE DATABASE n8n;

CREATE TABLE items (
  id            bigserial PRIMARY KEY,
  source        text NOT NULL CHECK (source IN ('email', 'form', 'upload')),
  external_id   text,                          -- Mailpit/Gmail message id, form submission id
  sender        text NOT NULL DEFAULT '',
  subject       text NOT NULL DEFAULT '',
  body          text NOT NULL DEFAULT '',
  attachments   jsonb NOT NULL DEFAULT '[]',  -- [{name, method, chars}]
  received_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source, external_id)                 -- idempotent intake: the same message twice is one item
);
CREATE TABLE results (
  item_id       bigint PRIMARY KEY REFERENCES items(id),
  provider      text NOT NULL,
  model         text NOT NULL,
  category      text NOT NULL,
  extraction    jsonb NOT NULL,
  decision      text NOT NULL CHECK (decision IN ('auto', 'review', 'discard')),
  reasons       jsonb NOT NULL,
  input_tokens  int NOT NULL DEFAULT 0,
  output_tokens int NOT NULL DEFAULT 0,
  latency_ms    int NOT NULL DEFAULT 0,
  status        text NOT NULL CHECK (status IN ('routed', 'pending_review', 'approved', 'rejected', 'discarded')),
  reviewed_by   text,
  reviewed_at   timestamptz,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX results_queue ON results (status, created_at) WHERE status = 'pending_review';
-- Destinations (default store; the Airtable adapter writes the same rows to Airtable when configured).
CREATE TABLE invoices (item_id bigint PRIMARY KEY REFERENCES items(id), vendor text, invoice_number text,
  invoice_date date, due_date date, currency text, subtotal numeric(12,2), tax numeric(12,2), total numeric(12,2),
  po_number text, line_items jsonb, UNIQUE (vendor, invoice_number));
CREATE TABLE orders (item_id bigint PRIMARY KEY REFERENCES items(id), customer text, customer_email text,
  order_reference text, items jsonb, requested_delivery date, shipping_address text);
CREATE TABLE leads (item_id bigint PRIMARY KEY REFERENCES items(id), name text, email text, company text,
  phone text, interest text, budget text);
