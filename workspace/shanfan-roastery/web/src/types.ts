export type RoastStatus = "ROASTING" | "COMPLETED" | "VOIDED";

export interface Roast {
  id: number; code: string; greenLotId: number; bean: string;
  plannedKg: string; plannedGrams: number;
  greenInputKg: string | null; greenInputGrams: number | null;
  outputKg: string | null; outputGrams: number | null;
  status: RoastStatus; note: string;
  createdAt: string; startedAt: string; completedAt: string | null; completedBy: string | null;
  commandId: string | null; version: number; roastedLotId: number | null;
}

export interface GreenLot {
  id: number; code: string; bean: string; process: string;
  receivedKg: string; receivedGrams: number; consumedGrams: number; adjustGrams: number;
  availableGrams: number; receivedAt: string; createdAt: string;
}

export interface RoastedLot {
  id: number; code: string; roastId: number; bean: string;
  gramsIn: number; shippedGrams: number; adjustGrams: number; reservedGrams: number;
  availableGrams: number; status: string; createdAt: string;
}

export interface Reservation {
  id: number; orderNo: string; roastedLotId: number; qtyGrams: number; status: string;
  commandId: string; createdAt: string; cancelledAt: string | null;
}

export interface LedgerEntry {
  id: number; entryNo: string; entryType: string; account: string;
  greenLotId: number | null; roastedLotId: number | null; roastId: number | null; reservationId: number | null;
  qtyKg: string | null; qtyGrams: number; businessDate: string; occurredAt: string;
  operationId: string | null; note: string; createdAt: string;
}

export interface Page<T> { items: T[]; total: number; limit: number; offset: number; }
export type RoastPage = Page<Roast>;
export type RoastedLotPage = Page<RoastedLot>;
export type GreenLotPage = Page<GreenLot>;

export interface RoastDetail { roast: Roast; greenLot: GreenLot; roastedLot: RoastedLot | null; ledger: LedgerEntry[]; }
export interface RoastedLotDetail { roastedLot: RoastedLot; reservations: Reservation[]; ledger: LedgerEntry[]; }

export interface DailyRow {
  date: string; completedCount: number; greenInputGrams: number; outputGrams: number;
  yieldPercent: string; reservedCount: number; reservedGrams: number;
}
export interface DailyReport {
  date: string | null; month: string | null; days: DailyRow[]; totals: DailyRow;
}
