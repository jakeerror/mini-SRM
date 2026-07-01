export type Role = "requester" | "approver";

export type RequestStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "ordered"
  | "delivered"
  | "closed"
  | "rejected";

export type DeliveryStatus = "pending" | "shipped" | "delivered";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface Material {
  id: number;
  name: string;
  unit: string;
  category: string;
  base_price: string;
  is_active: boolean;
}

export interface Supplier {
  id: number;
  name: string;
  inn: string;
  contact_person?: string | null;
  phone?: string | null;
  email?: string | null;
}

export interface RequestItem {
  id: number;
  material_id: number;
  quantity: string;
  expected_price: string;
  line_total: string;
  material?: Material | null;
}

export interface PurchaseOrder {
  id: number;
  request_id: number;
  supplier_id: number;
  approver_id: number;
  order_date: string;
  delivery_status: DeliveryStatus;
  supplier?: Supplier | null;
}

export interface PurchaseRequest {
  id: number;
  author_id: number;
  status: RequestStatus;
  comment?: string | null;
  rejection_reason?: string | null;
  items: RequestItem[];
  order?: PurchaseOrder | null;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface NewRequestItem {
  material_id: number;
  quantity: string;
  expected_price: string;
}
