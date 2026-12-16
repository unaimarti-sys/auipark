import * as Access from '../models/access.model.js';

/** POST /api/barrier/check  { parking_id, matricula, sentido, barrera } — lo llama el lector de matrículas */
export async function check(req, res) {
  const b = req.body || {};
  const result = await Access.check({
    parkingId: Number(b.parking_id), plate: b.matricula, direction: b.sentido, barrier: b.barrera,
  });
  res.json(result);
}

/** GET /api/admin/accesses · GET /api/empleado/accesses */
export async function list(req, res) {
  const parkingId = req.user.rol === 'empleado' ? req.user.parking_id : req.query.parking;
  const results = await Access.list({ parkingId, limit: req.query.limit });
  res.json({ results, count: results.length });
}
