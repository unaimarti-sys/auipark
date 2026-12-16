import { useCallback, useEffect, useState } from 'react';
import { DoorOpen, RefreshCw } from 'lucide-react';
import api from '../../services/api.js';
import { formatDateTime } from '../../models/reservation.model.js';

/** Registro de la barrera física (Sprint 3): se refresca solo cada 5 s */
export default function AccessLog({ endpoint, showParking = false }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    try {
      const data = await api.get(endpoint);
      setRows(data.results);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, [endpoint]);

  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  return (
    <section className="panel-section">
      <div className="panel-section__head">
        <h2><DoorOpen size={18} /> Barrera · últimos accesos</h2>
        <button type="button" className="btn btn--ghost btn--sm" onClick={load}>
          <RefreshCw size={14} /> Actualizar
        </button>
      </div>
      {error && <p className="muted">{error}</p>}
      {rows.length === 0 ? (
        <p className="muted">Todavía no ha pasado ningún vehículo por la barrera.</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Hora</th>
                {showParking && <th>Parking</th>}
                <th>Matrícula</th>
                <th>Sentido</th>
                <th>Barrera</th>
                <th>Resultado</th>
                <th>Motivo</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id}>
                  <td>{formatDateTime(a.createdAt)}</td>
                  {showParking && <td>{a.parkingName}</td>}
                  <td><strong className="mono">{a.plate}</strong></td>
                  <td>{a.direction === 'entrada' ? 'Entrada' : 'Salida'}</td>
                  <td className="mono">{a.barrier}</td>
                  <td>
                    <span className={`status-badge status-badge--${a.allowed ? 'completed' : 'cancelled'}`}>
                      {a.allowed ? 'Abierta' : 'Denegada'}
                    </span>
                  </td>
                  <td>{a.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
