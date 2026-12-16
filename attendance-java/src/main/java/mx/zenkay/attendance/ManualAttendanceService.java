package mx.zenkay.attendance;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.HexFormat;
import java.util.Objects;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class ManualAttendanceService {
    private final JdbcClient db;
    private final ZoneId schoolTimezone;
    private final Clock clock = Clock.systemUTC();

    ManualAttendanceService(JdbcClient db, @Value("${zenkay.school-timezone}") String timezone) {
        this.db = db;
        this.schoolTimezone = ZoneId.of(timezone);
    }

    @Transactional
    Registration register(AttendanceAccess.Actor actor, String studentId, String type, UUID key) {
        String id = movementId(actor, key);
        var previous = db.sql("SELECT * FROM attendance WHERE school_id = ? AND id = ?")
                .params(actor.schoolId(), id).query(this::movement).optional();
        if (previous.isPresent()) {
            return replay(previous.get(), studentId, type);
        }

        var student = db.sql("""
                SELECT nombre, correo_tutor FROM students
                WHERE school_id = ? AND id = ? AND active = true FOR SHARE
                """).params(actor.schoolId(), studentId)
                .query((row, number) -> new Student(row.getString("nombre"), row.getString("correo_tutor")))
                .optional().orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "El alumno está inactivo o no existe."));

        var timestamp = OffsetDateTime.ofInstant(clock.instant(), ZoneOffset.UTC);
        var added = db.sql("""
                INSERT INTO attendance (id, school_id, student_id, student_name, timestamp, local_date, type, is_manual)
                VALUES (?, ?, ?, ?, ?, ?, ?, true)
                ON CONFLICT (id) DO NOTHING RETURNING *
                """).params(id, actor.schoolId(), studentId, student.name(), timestamp,
                timestamp.atZoneSameInstant(schoolTimezone).toLocalDate(), type).query(this::movement).optional();
        if (added.isEmpty()) {
            var concurrent = db.sql("SELECT * FROM attendance WHERE school_id = ? AND id = ?")
                    .params(actor.schoolId(), id).query(this::movement).single();
            return replay(concurrent, studentId, type);
        }

        if (student.email() != null && !student.email().isBlank()) {
            db.sql("INSERT INTO email_outbox (id, recipient, student_name, kind) VALUES (?, ?, ?, ?)")
                    .params(id, student.email(), student.name(), type).update();
        }
        return new Registration(added.get(), true);
    }

    @Transactional
    void voidMovement(AttendanceAccess.Actor actor, String id, String reason) {
        int changed = db.sql("""
                UPDATE attendance SET voided = true, void_reason = ?, voided_by = ?, voided_at = now(), updated_at = now()
                WHERE school_id = ? AND id = ? AND is_manual = true AND type IN ('entrada', 'salida') AND voided = false
                """).params(reason, actor.uid(), actor.schoolId(), id).update();
        if (changed == 0) {
            boolean repeated = db.sql("""
                    SELECT EXISTS (SELECT 1 FROM attendance WHERE school_id = ? AND id = ? AND is_manual = true
                      AND type IN ('entrada', 'salida') AND voided = true AND voided_by = ? AND void_reason = ?)
                    """).params(actor.schoolId(), id, actor.uid(), reason).query(Boolean.class).single();
            if (!repeated) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "El movimiento manual no existe o ya fue anulado.");
            }
            return;
        }
        db.sql("UPDATE email_outbox SET status = 'cancelled' WHERE id = ? AND status = 'pending'")
                .param(id).update();
    }

    private Registration replay(Movement movement, String studentId, String type) {
        if (!movement.isManual() || !Objects.equals(studentId, movement.studentId()) || !Objects.equals(type, movement.type())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "La clave de registro ya se usó para otro movimiento.");
        }
        return new Registration(movement, false);
    }

    private Movement movement(ResultSet row, int number) throws SQLException {
        return new Movement(row.getString("id"), row.getString("student_id"), row.getString("student_name"),
                row.getObject("timestamp", OffsetDateTime.class), row.getObject("local_date", LocalDate.class),
                row.getString("type"), row.getBoolean("is_manual"),
                row.getBoolean("voided"), row.getString("void_reason"), row.getString("voided_by"),
                row.getObject("voided_at", OffsetDateTime.class));
    }

    private String movementId(AttendanceAccess.Actor actor, UUID key) {
        // La clave primaria existente permite deduplicar sin migrar instalaciones V9.
        String scope = actor.schoolId() + "\n" + actor.uid() + "\n" + key;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(scope.getBytes(StandardCharsets.UTF_8));
            return "manual-" + HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 no está disponible", error);
        }
    }

    private record Student(String name, String email) {}

    record Movement(String id, String studentId, String studentName, OffsetDateTime timestamp, LocalDate localDate, String type,
                    boolean isManual, boolean voided, String voidReason, String voidedBy, OffsetDateTime voidedAt) {}

    record Registration(Movement movement, boolean created) {}
}
