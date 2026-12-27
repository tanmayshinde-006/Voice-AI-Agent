SELECT t.name AS technician, b.slot_code, v.id AS visit, c.name AS customer, v.appliance, b.status
FROM technicians t
LEFT JOIN slot_bookings b ON b.technician_id = t.id AND b.status <> 'released' AND b.visit_date = (SELECT MAX(visit_date) FROM visits)
LEFT JOIN visits v ON v.id = b.visit_id
LEFT JOIN customers c ON c.id = v.customer_id
ORDER BY t.name, b.slot_code;
