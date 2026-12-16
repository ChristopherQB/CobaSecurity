-- Diagnóstico de solo lectura. Muestra cantidades, sin exponer datos de alumnos.
BEGIN TRANSACTION READ ONLY;

SELECT count(*) FILTER (WHERE s.id IS NULL) AS movimientos_sin_alumno,
       count(*) FILTER (WHERE s.id IS NOT NULL AND s.school_id <> a.school_id) AS movimientos_de_otro_plantel,
       count(*) FILTER (WHERE a.voided AND (a.voided_at IS NULL OR a.voided_by IS NULL)) AS anulaciones_sin_auditoria
FROM attendance a LEFT JOIN students s ON s.id=a.student_id;

SELECT count(*) FILTER (WHERE s.enrollment_status='done' AND f.student_id IS NULL) AS alumnos_sin_plantilla,
       count(*) FILTER (WHERE f.school_id<>s.school_id) AS plantillas_de_otro_plantel
FROM students s LEFT JOIN fingerprints f ON f.student_id=s.id;

SELECT e.kind, e.status, count(*) AS total, min(e.created_at) AS movimiento_mas_antiguo
FROM email_outbox e GROUP BY e.kind,e.status ORDER BY e.kind,e.status;

SELECT count(*) AS correos_sin_movimiento FROM email_outbox e
WHERE NOT EXISTS (SELECT 1 FROM attendance a WHERE a.id=e.id);

SELECT count(*) AS grupos_de_matriculas_activas_duplicadas FROM (
    SELECT school_id, lower(btrim(matricula)) FROM students
    WHERE active AND btrim(matricula)<>''
    GROUP BY school_id, lower(btrim(matricula)) HAVING count(*)>1
) duplicates;

COMMIT;
