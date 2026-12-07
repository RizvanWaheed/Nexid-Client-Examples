/** Outcome of one API call, shown on the Orders page. */
export interface ApiResult {
  readonly method: string;
  readonly path: string;
  readonly status: number;
  readonly body: string;
}
