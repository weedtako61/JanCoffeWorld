export type Numeric = number | string;

export interface Category {
  id: number;
  name: string;
  slug: string;
  parent_id: number | null;
  description: string;
  seo_title?: string | null;
  seo_description?: string | null;
}

export interface CategoryAttribute {
  key: string;
  label: string;
  type: string;
  unit?: string | null;
  options?: unknown[] | Record<string, unknown> | null;
  is_filterable: boolean;
}

export interface PriceTier {
  min_qty: Numeric;
  price_kop: number;
}

export interface CatalogProduct {
  id: number;
  sku: string;
  category_id: number;
  name: string;
  slug: string;
  short_description: string;
  description_html?: string;
  price_kop: number;
  vat_rate: string;
  base_unit: string;
  units_per_pack: Numeric;
  stock_quantity: Numeric;
  reserved_quantity: Numeric;
  availability: string;
  lead_time_text?: string | null;
  is_service?: boolean;
  is_bundle: boolean;
  is_marked: boolean;
  attributes: Record<string, unknown>;
  is_demo: boolean;
  seo_title?: string | null;
  seo_description?: string | null;
  main_image?: string | null;
  image_alt?: string | null;
  price_tiers: PriceTier[];
}

export interface ProductDetails {
  product: CatalogProduct;
  images: Array<{ file_path: string; is_main: boolean; alt: string }>;
  price_tiers: PriceTier[];
  bundle_items: Array<{ product_id: number; sku: string; name: string; quantity: Numeric }>;
  related: Array<{ id: number; name: string; slug: string; type: string }>;
}

export interface CartLine {
  product_id: number;
  sku: string;
  name: string;
  quantity: Numeric;
  unit_price_kop: number;
  line_total_kop: number;
  vat_kop: number;
  available_quantity: Numeric;
  availability: string;
  warning?: string | null;
}

export interface CartSnapshot {
  items: CartLine[];
  subtotal_kop: number;
  vat_total_kop: number;
  total_kop: number;
}

export interface CustomerOrder {
  id: number;
  order_number: string;
  status: string;
  payment_status: string;
  subtotal_kop: number;
  vat_total_kop: number;
  total_kop: number;
  delivery_cost_kop: number | null;
  delivery_cost_status: string;
  created_at: string;
  guest_access_token?: string;
}

export interface DrinkRecipe {
  id: number;
  name: string;
  slug: string;
  suggested_markup_percent: Numeric;
}
