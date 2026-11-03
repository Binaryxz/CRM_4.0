// Finished jobs keep the full event payload in Redis; with a small managed
// Redis (250 MB) the upstream 1000 jobs / 4 h per queue filled it up.
export const QUEUE_RETENTION = {
  completedMaxAge: 3600, // 1 hour
  completedMaxCount: 100,
  failedMaxAge: 604800, // 7 days (7*24*3600s)
  failedMaxCount: 200,
};
