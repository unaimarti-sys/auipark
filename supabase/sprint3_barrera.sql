-- =====================================================================
--  AuiPark · Sprint 3 · Barrera física (ESP32 + lector de matrículas)
--  Ejecutar en Supabase → SQL Editor DESPUÉS de schema.sql (no borra nada).
-- =====================================================================

-- Hora real a la que el coche cruza la barrera (la reserva solo guarda la prevista)
alter table public.reservas add column if not exists entrada_real timestamptz;
alter table public.reservas add column if not exists salida_real  timestamptz;

-- Registro de TODOS los intentos de paso por una barrera (permitidos y denegados)
create table if not exists public.accesos (
  id          bigint generated always as identity primary key,
  parking_id  bigint not null references public.parkings(id) on delete cascade,
  barrera     text   not null,                       -- id del dispositivo, p. ej. barrera-1-entrada
  sentido     text   not null check (sentido in ('entrada','salida')),
  matricula   text   not null,
  reserva_id  bigint references public.reservas(id) on delete set null,
  permitido   boolean not null,
  motivo      text   not null,
  creado_en   timestamptz not null default now()
);
create index if not exists idx_accesos_parking_fecha on public.accesos (parking_id, creado_en desc);

alter table public.accesos enable row level security;   -- sin políticas: solo la API

-- ---------------------------------------------------------------------
-- FUNCIÓN: decidir si la barrera se abre y dejarlo registrado
--  · entrada: reserva confirmada (pagada) de esa matrícula en ese parking,
--             dentro de su franja (se admite llegar 30 min antes) y sin haber entrado ya
--  · salida:  reserva confirmada que ya entró → se finaliza y se liberan las plazas
-- ---------------------------------------------------------------------
create or replace function public.registrar_acceso(
  p_parking bigint, p_matricula text, p_sentido text, p_barrera text
) returns json
language plpgsql
set search_path = public
as $$
declare
  v_mat   text := upper(regexp_replace(coalesce(p_matricula, ''), '[\s-]', '', 'g'));
  v_res   reservas%rowtype;
  v_ok    boolean := false;
  v_motivo text;
begin
  if p_sentido not in ('entrada', 'salida') then
    raise exception 'SENTIDO_NO_VALIDO';
  end if;

  if p_sentido = 'entrada' then
    select r.* into v_res
      from reservas r join vehiculos v on v.id = r.vehiculo_id
     where r.parking_id = p_parking and v.matricula = v_mat
       and r.estado = 'confirmada' and r.entrada_real is null
       and now() between r.entrada - interval '30 minutes' and r.salida
     order by r.entrada
     limit 1
     for update of r;
    if found then
      update reservas set entrada_real = now(), actualizado_en = now() where id = v_res.id;
      v_ok := true; v_motivo := 'Reserva ' || v_res.codigo || ' válida';
    elsif exists (select 1 from reservas r join vehiculos v on v.id = r.vehiculo_id
                   where r.parking_id = p_parking and v.matricula = v_mat
                     and r.estado = 'confirmada' and r.entrada_real is null and now() < r.entrada) then
      v_motivo := 'Llega antes de la hora de su reserva';
    elsif exists (select 1 from reservas r join vehiculos v on v.id = r.vehiculo_id
                   where r.parking_id = p_parking and v.matricula = v_mat
                     and r.estado = 'confirmada' and r.entrada_real is not null) then
      v_motivo := 'El vehículo ya está dentro del parking';
    else
      v_motivo := 'Sin reserva pagada para hoy en este parking';
    end if;
  else
    select r.* into v_res
      from reservas r join vehiculos v on v.id = r.vehiculo_id
     where r.parking_id = p_parking and v.matricula = v_mat
       and r.estado = 'confirmada' and r.entrada_real is not null
     order by r.entrada_real desc
     limit 1
     for update of r;
    if found then
      update reservas set salida_real = now(), estado = 'finalizada', actualizado_en = now() where id = v_res.id;
      update parkings set disponibles = least(capacidad, disponibles + v_res.plazas), actualizado_en = now()
       where id = v_res.parking_id;
      v_ok := true;
      v_motivo := case when now() > v_res.salida then 'Salida con retraso (reserva ' || v_res.codigo || ')'
                       else 'Salida registrada (reserva ' || v_res.codigo || ')' end;
    else
      v_motivo := 'El vehículo no consta dentro del parking';
    end if;
  end if;

  insert into accesos (parking_id, barrera, sentido, matricula, reserva_id, permitido, motivo)
  values (p_parking, coalesce(p_barrera, '?'), p_sentido, v_mat, v_res.id, v_ok, v_motivo);

  return json_build_object('permitido', v_ok, 'motivo', v_motivo, 'matricula', v_mat,
                           'reserva', case when v_res.id is null then null else v_res.codigo end);
end;
$$;

revoke execute on function public.registrar_acceso(bigint, text, text, text) from public, anon, authenticated;
