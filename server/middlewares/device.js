import crypto from 'node:crypto';
import { config } from '../config.js';
import { HttpError } from '../errors.js';

/** Solo el lector de matrículas (con la clave BARRIER_API_KEY en la cabecera X-Device-Key) puede pedir aperturas */
export function requireDevice(req, _res, next) {
  const given = Buffer.from(String(req.headers['x-device-key'] || ''));
  const expected = Buffer.from(config.barrierApiKey || '');
  if (!expected.length || given.length !== expected.length || !crypto.timingSafeEqual(given, expected)) {
    return next(new HttpError(401, 'Dispositivo no autorizado'));
  }
  next();
}
