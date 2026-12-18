create unique index if not exists appointments_doctor_date_time_key
    on public.appointments (doctor_id, appointment_date, appointment_time);
