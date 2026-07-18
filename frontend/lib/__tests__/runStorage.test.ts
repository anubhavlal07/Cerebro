import {
  RUN_STORAGE_VERSION,
  clearAll,
  deleteRun,
  loadRun,
  loadRuns,
  saveRun,
  type PersistedRun,
} from "@/lib/runStorage";

const KEY = "cerebro:runs:v1";

const mk = (threadId: string, savedAt = "2026-07-18T00:00:00.000Z"): PersistedRun => ({
  threadId,
  question: `question for ${threadId}`,
  phase: "done",
  nodeStates: {},
  nodeMessages: {},
  findings: [],
  reportText: `report ${threadId}`,
  critique: null,
  interrupt: null,
  narration: [],
  metrics: null,
  lastCheckpointId: null,
  savedAt,
});

beforeEach(() => {
  clearAll();
  jest.restoreAllMocks();
});

describe("runStorage", () => {
  it("round-trips a saved run", () => {
    saveRun(mk("t1"));
    expect(loadRuns()).toHaveLength(1);
    expect(loadRun("t1")?.reportText).toBe("report t1");
    expect(loadRun("missing")).toBeNull();
  });

  it("keeps runs newest-first", () => {
    saveRun(mk("t1"));
    saveRun(mk("t2"));
    expect(loadRuns().map((r) => r.threadId)).toEqual(["t2", "t1"]);
  });

  it("upserts by threadId (replace + move to front, no duplicates)", () => {
    saveRun(mk("t1"));
    saveRun(mk("t2"));
    saveRun({ ...mk("t1"), reportText: "updated" });
    const runs = loadRuns();
    expect(runs.map((r) => r.threadId)).toEqual(["t1", "t2"]);
    expect(loadRun("t1")?.reportText).toBe("updated");
  });

  it("caps history at 10 runs, evicting the oldest", () => {
    for (let i = 1; i <= 11; i++) saveRun(mk(`t${i}`));
    const runs = loadRuns();
    expect(runs).toHaveLength(10);
    expect(runs[0].threadId).toBe("t11");
    expect(runs.some((r) => r.threadId === "t1")).toBe(false);
  });

  it("deletes one run and clears all", () => {
    saveRun(mk("t1"));
    saveRun(mk("t2"));
    deleteRun("t1");
    expect(loadRuns().map((r) => r.threadId)).toEqual(["t2"]);
    clearAll();
    expect(loadRuns()).toEqual([]);
  });

  it("returns [] on a version mismatch", () => {
    window.localStorage.setItem(
      KEY,
      JSON.stringify({ version: RUN_STORAGE_VERSION + 1, runs: [mk("t1")] }),
    );
    expect(loadRuns()).toEqual([]);
  });

  it("returns [] on corrupt JSON", () => {
    window.localStorage.setItem(KEY, "{ not json");
    expect(loadRuns()).toEqual([]);
  });

  it("recovers from a quota error by evicting the oldest and retrying", () => {
    saveRun(mk("t1"));
    saveRun(mk("t2"));

    const realSet = Storage.prototype.setItem;
    let calls = 0;
    jest.spyOn(Storage.prototype, "setItem").mockImplementation(function (
      this: Storage,
      k: string,
      v: string,
    ) {
      calls += 1;
      if (calls === 1) {
        const err = new Error("quota");
        err.name = "QuotaExceededError";
        throw err;
      }
      return realSet.call(this, k, v);
    });

    saveRun(mk("t3"));

    // First write threw → oldest (t1) evicted → retry stored [t3, t2].
    expect(loadRuns().map((r) => r.threadId)).toEqual(["t3", "t2"]);
  });
});
