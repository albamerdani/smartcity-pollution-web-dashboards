/* One function per backend endpoint (see /api/docs/ for the OpenAPI spec). */
import client from './client'

const get = (url, params) => client.get(url, { params }).then((r) => r.data)
const post = (url, body) => client.post(url, body).then((r) => r.data)

export const api = {
  config: () => get('config/'),
  overview: () => get('overview/'),
  mapState: (params) => get('map/state/', params),
  nodes: () => get('nodes/'),
  node: (name) => get(`nodes/${encodeURIComponent(name)}/`),
  timeseries: (params) => get('timeseries/', params),
  timeseriesNodes: (params) => get('timeseries/nodes/', params),
  daily: (param, days = 30) => get('analytics/daily/', { param, days }),
  diurnal: (param, days = 14) => get('analytics/diurnal/', { param, days }),
  exceedances: (param = 'pm25', days = 30) => get('analytics/exceedances/', { param, days }),
  forecast: (params) => get('forecasts/', params),
  liveLatest: () => get('live/latest/'),
  // auth
  login: (username, password) => post('auth/login/', { username, password }),
  me: () => get('auth/me/'),
  // staff
  staffNodes: () => get('staff/nodes/'),
  staffNode: (name) => get(`staff/nodes/${encodeURIComponent(name)}/`),
  staffRuns: () => get('staff/forecast-runs/'),
  staffRun: (id) => get(`staff/forecast-runs/${id}/`),
  staffRunSeries: (id, node, param) => get(`staff/forecast-runs/${id}/series/`, { node, param }),
  staffGenerate: (body = {}) => post('staff/forecast-runs/', body),
  staffModels: () => get('staff/models/'),
  staffModelMetrics: (v) => get(`staff/models/${encodeURIComponent(v)}/metrics/`),
  staffActivate: (v) => post(`staff/models/${encodeURIComponent(v)}/activate/`, {}),
  staffJobs: () => get('staff/training-jobs/'),
  staffTrain: (body) => post('staff/training-jobs/', body),
  staffStatus: () => get('staff/status/'),
}
