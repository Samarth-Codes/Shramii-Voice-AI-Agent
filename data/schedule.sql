-- Parameters are the simulation ID and tomorrow's date in India.
SELECT technician, slot, customer FROM final_schedule
WHERE run = %s AND day = %s
ORDER BY technician, slot;
