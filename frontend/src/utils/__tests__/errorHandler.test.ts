import { describe, it, expect } from "vitest";
import { getErrorMessage } from "../errorHandler";

describe("getErrorMessage", () => {
  it("returns mapped message for known error code", () => {
    const error = {
      response: {
        data: { error_code: "E2001", message: "Invalid credentials" },
        status: 401,
      },
    };
    const msg = getErrorMessage(error);
    expect(msg).toContain("이메일");
  });

  it("returns backend message for unknown error code", () => {
    const error = {
      response: {
        data: { error_code: "E9999", message: "커스텀 에러" },
        status: 400,
      },
    };
    expect(getErrorMessage(error)).toBe("커스텀 에러");
  });

  it("handles network error", () => {
    const error = { message: "Network Error" };
    expect(getErrorMessage(error)).toContain("네트워크");
  });

  it("handles timeout error", () => {
    const error = { code: "ECONNABORTED" };
    expect(getErrorMessage(error)).toContain("시간");
  });

  it("returns default for unknown error shape", () => {
    expect(getErrorMessage({})).toContain("알 수 없는");
  });
});
