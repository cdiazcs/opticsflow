export const statuses = {
  DRAFT: "Borrador",
  PENDING_REVIEW: "Por revisar",
  CONFIRMED: "Confirmada",
  CANCELLED: "Anulada",
};
export type Supplier = {
  id: string;
  name: string;
  ruc: string;
  active: boolean;
  trade_name: string;
  contact: string;
};
export const itemFields = {
  sku: "Referencia",
  description: "Descripción",
  brand: "Marca",
  model: "Modelo",
  color: "Color",
  size: "Calibre",
  material: "Material",
  internal: "Código interno",
  quantity: "Unidades",
  cost: "Costo unitario",
  discount: "Descuento",
  base: "Base neta",
  tax: "Impuesto",
  gross: "Importe bruto",
  unit_gross: "Precio con IGV",
};
export type Line = Record<
  Exclude<keyof typeof itemFields, "quantity">,
  string
> & {
  quantity: number;
  basis: "net" | "gross";
  allocations: { code: string; quantity: number }[];
};
export const headerFields = {
  doc_type: "Tipo de comprobante",
  series: "Serie",
  number: "Correlativo",
  issued: "Emisión",
  due: "Vencimiento",
  payment: "Condición de pago",
  currency: "Moneda",
  subtotal: "Subtotal neto",
  discount: "Descuento global",
  tax: "Impuestos (IGV)",
  total: "Total",
};
export type Draft = Record<keyof typeof headerFields, string> & {
  supplier_id: string;
  source: string;
  trace: string;
  items: Line[];
  version?: number;
  status: keyof typeof statuses;
};
export type Order = Draft & {
  id: string;
  registered: string;
  supplier: Supplier;
};
export type Summary = Pick<
  Order,
  "id" | "series" | "number" | "issued" | "status" | "total" | "currency"
> & { supplier: string; units: number };
export type Extracted = Partial<Draft> & {
  supplier?: Partial<Supplier>;
  warnings: string[];
  pages?: { page: number; text: string; confidence: number | null }[];
};
export function line(source?: Partial<Line>): Line {
  const item: Line = {
    sku: "",
    description: "",
    brand: "",
    model: "",
    color: "",
    size: "",
    material: "",
    internal: "",
    quantity: source ? Number(source.quantity) || 0 : 1,
    cost: "",
    discount: "0",
    base: "",
    tax: "",
    gross: "",
    unit_gross: "",
    basis: source?.basis || "net",
    allocations: source?.allocations || [],
  };
  for (const k of Object.keys(itemFields) as (keyof typeof itemFields)[])
    if (k !== "quantity" && source?.[k]) item[k] = String(source[k]);
  return item;
}
export function draft(data?: Partial<Draft>): Draft {
  const d: Draft = {
    supplier_id: data?.supplier_id || "",
    series: "",
    number: "",
    issued: "",
    due: "",
    payment: "",
    currency: data ? "" : "PEN",
    doc_type: "01",
    subtotal: "",
    discount: "0",
    tax: "",
    total: "",
    source: data?.source || "MANUAL",
    trace: data?.trace || "",
    items: data?.items?.length ? data.items.map(line) : [line()],
    version: data?.version,
    status: data?.status || "DRAFT",
  };
  for (const k of Object.keys(headerFields) as (keyof typeof headerFields)[])
    if (data?.[k]) d[k] = String(data[k]);
  return d;
}
export const matches = {
  EXACT_MATCH: "Exacta",
  POSSIBLE_MATCH: "Sugerencia",
  AMBIGUOUS: "Ambigua",
  NOT_FOUND: "Sin coincidencia",
  INVALID: "Faltan datos",
};
export type Candidate = {
  codigo: string;
  marca: string;
  modelo: string;
  color: string;
  talla: string;
};
export type Match = { status: keyof typeof matches; options: Candidate[] };
