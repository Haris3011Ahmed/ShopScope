export class ApiError extends Error {
  response: { status: number; data: any };
  constructor(status: number, data: any) {
    super(data?.detail ?? "Request failed");
    this.response = { status, data };
  }
}
