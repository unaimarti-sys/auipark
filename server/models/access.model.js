import { query } from '../db.js';
import { HttpError } from '../errors.js';

/** Pregunta a Postgres si la barrera se abre (y deja el intento registrado en "accesos") */
export async function check({ parkingId, plate, direction, barrier }) {
  if (!Number.isInteger(parkingId) || parkingId < 1) throw new HttpError(422, 'parking_id no válido');
  if (!['entrada', 'salida'].includes(direction)) throw new HttpError(422, 'sentido debe ser "entrada" o "salida"');
  const clean = String(plate || '').toUpperCase().replace(/[\s-]/g, '');
  if (!/^[A-Z0-9]{4,10}$/.test(clean)) throw new HttpError(422, 'Matrícula no válida');
  const { rows } = await query('select registrar_acceso($1, $2, $3, $4) as r', [
    parkingId, clean, direction, String(barrier || '?').slice(0, 60),
  ]);
  return rows[0].r;
}

/** Últimos accesos (admin: todos · empleado: su parking) */
export async function list({ parkingId, limit = 100 } = {}) {
  const params = [];
  let where = '';
  if (parkingId) { params.push(Number(parkingId)); where = 'where a.parking_id = $1'; }
  params.push(Math.min(Number(limit) || 100, 500));
  const { rows } = await query(
    `select a.id, a.parking_id as "parkingId", p.nombre as "parkingName", a.barrera as barrier, a.sentido as direction,
            a.matricula as plate, r.codigo as "reservationCode", a.permitido as allowed, a.motivo as reason, a.creado_en as "createdAt"
       from accesos a join parkings p on p.id = a.parking_id left join reservas r on r.id = a.reserva_id
       ${where} order by a.creado_en desc limit $${params.length}`,
    params
  );
  return rows;
}
