export interface ApiHealth {
  service: string;
  status: 'ok' | 'degraded';
  timestamp: string;
}

export interface WorkerHeartbeat {
  worker_id: string;
  host: string;
  max_concurrent: number;
  heartbeat_ts: number;
}
