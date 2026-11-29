import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import fs from "node:fs";
import path from "node:path";
import { cwd } from "node:process";
import {
  DATA_SOURCES,
  SOURCE_LABELS,
  computeAnalyticsFromRecords,
  loadDashboardData,
} from "./dataProvider";
import { Topbar } from "./components/Topbar";

const demoJsonPath = path.resolve(cwd(), "public/demo/payments_5000.json");
const real5000Records = JSON.parse(fs.readFileSync(demoJsonPath, "utf-8"));

function makeLiveApiClient(overrides = {}) {
  return {
    summary: vi.fn().mockResolvedValue([
      {
        total_payments: 10000,
        total_payment_amount: 500000,
        successful_payments: 8000,
        failed_payments: 1200,
        pending_payments: 800,
        success_rate_percentage: 80.0,
      },
    ]),
    paymentMethods: vi.fn().mockResolvedValue([]),
    dailyPayments: vi.fn().mockResolvedValue([]),
    sales: vi.fn().mockResolvedValue({ kpis: { total_revenue: 500000 }, daily_revenue: [] }),
    mlModels: vi.fn().mockResolvedValue(null),
    mlMetrics: vi.fn().mockResolvedValue(null),
    mlDrift: vi.fn().mockResolvedValue(null),
    pipelineStatus: vi.fn().mockResolvedValue(null),
    warehouseStatus: vi.fn().mockResolvedValue({
      warehouse_status: "RUNNING",
      is_stale: false,
      last_successful_refresh: "2026-11-30T00:00:00Z",
    }),
    ...overrides,
  };
}

describe("Centralized Data Provider & 5,000-Record Fallback (Tests 6-12)", () => {
  it("Test 6: API success selects LIVE", async () => {
    const res = await loadDashboardData({
      apiClient: makeLiveApiClient(),
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(res.source).toBe(DATA_SOURCES.LIVE);
    expect(res.sourceLabel).toBe("CONNECTED — LIVE DATA");
    expect(res.isSynthetic).toBe(false);
    expect(res.totalRecords).toBe(10000);
  });

  it("Test 7: API timeout selects CACHED when snapshot exists, or DEMO when absent", async () => {
    const timeoutApi = makeLiveApiClient({
      summary: vi.fn().mockRejectedValue(new DOMException("Aborted", "AbortError")),
    });

    const cachedRes = await loadDashboardData({
      apiClient: timeoutApi,
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: { summary: { total_payments: 999 }, methods: [], daily: [], sales: null },
    });
    expect(cachedRes.source).toBe(DATA_SOURCES.CACHED);
    expect(cachedRes.sourceLabel).toBe("OFFLINE — LAST SUCCESSFUL SNAPSHOT");

    const demoRes = await loadDashboardData({
      apiClient: timeoutApi,
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(demoRes.source).toBe(DATA_SOURCES.DEMO);
    expect(demoRes.totalRecords).toBe(5000);
    expect(demoRes.isSynthetic).toBe(true);
  });

  it("Test 8: HTTP 500 selects CACHED or DEMO", async () => {
    const err500Api = makeLiveApiClient({
      summary: vi.fn().mockRejectedValue(new Error("API error 500")),
    });

    const demoRes = await loadDashboardData({
      apiClient: err500Api,
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(demoRes.source).toBe(DATA_SOURCES.DEMO);
    expect(demoRes.summary.total_payments).toBe(5000);

    const computed = computeAnalyticsFromRecords(real5000Records);
    expect(demoRes.summary.total_payment_amount).toBe(computed.summary.total_payment_amount);
  });

  it("Test 9: Databricks unavailable (is_stale=true) selects CACHED fallback", async () => {
    const staleApi = makeLiveApiClient({
      warehouseStatus: vi.fn().mockResolvedValue({
        warehouse_status: "STOPPED",
        is_stale: true,
        snapshot_status: "CACHED_SNAPSHOT",
      }),
    });
    const res = await loadDashboardData({
      apiClient: staleApi,
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(res.source).toBe(DATA_SOURCES.CACHED);
    expect(res.isSynthetic).toBe(false);
  });

  it("Test 10: API recovery switches back to LIVE", async () => {
    const offlineApi = makeLiveApiClient({
      summary: vi.fn().mockRejectedValue(new Error("Network offline")),
    });
    const first = await loadDashboardData({
      apiClient: offlineApi,
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(first.source).toBe(DATA_SOURCES.DEMO);

    const recovered = await loadDashboardData({
      apiClient: makeLiveApiClient(),
      loadDemoFn: async () => real5000Records,
      cachedSnapshot: null,
    });
    expect(recovered.source).toBe(DATA_SOURCES.LIVE);
    expect(recovered.sourceLabel).toBe("CONNECTED — LIVE DATA");
  });

  it("Test 11 & 12: Demo warning appears correctly and is never labelled LIVE", () => {
    render(
      <Topbar
        title="Executive Overview"
        theme="light"
        onToggleTheme={() => {}}
        dataSource={DATA_SOURCES.DEMO}
        sourceLabel={SOURCE_LABELS[DATA_SOURCES.DEMO]}
        lastUpdated="2026-11-30T00:00:00Z"
        loading={false}
        onReload={() => {}}
        onWakeSync={() => {}}
        onOpenMobileMenu={() => {}}
      />
    );
    const pill = screen.getByTestId("source-status-pill");
    expect(pill.textContent).toContain("DEMO MODE — SYNTHETIC SAMPLE DATA (5,000 RECORDS)");
    expect(pill.className).toContain("stale");
    expect(pill.className).not.toContain("live");
  });
});
