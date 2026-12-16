package mx.zenkay.attendance;

import java.util.Map;
import java.util.UUID;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/manual-attendance")
class ManualAttendanceController {
    private final AttendanceAccess access;
    private final ManualAttendanceService service;

    ManualAttendanceController(AttendanceAccess access, ManualAttendanceService service) {
        this.access = access;
        this.service = service;
    }

    @PostMapping
    ResponseEntity<Map<String, Object>> register(
            HttpServletRequest httpRequest,
            @RequestHeader(value = "Idempotency-Key", required = false) String rawKey,
            @RequestBody MovementRequest request) {
        var actor = access.require(httpRequest, false);
        String studentId = requiredText(request.studentId(), 255, "Elige un alumno válido.");
        if (!"entrada".equals(request.type()) && !"salida".equals(request.type())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "El movimiento debe ser entrada o salida.");
        }
        UUID key = parseKey(rawKey);
        var result = service.register(actor, studentId, request.type(), key);
        return ResponseEntity.status(result.created() ? HttpStatus.CREATED : HttpStatus.OK)
                .body(Map.of("attendance", result.movement()));
    }

    @PostMapping("/{id}/void")
    Map<String, Boolean> voidMovement(
            HttpServletRequest httpRequest,
            @PathVariable String id, @RequestBody VoidRequest request) {
        var actor = access.require(httpRequest, true);
        service.voidMovement(actor, requiredText(id, 255, "Movimiento inválido."),
                requiredText(request.reason(), 500, "Escribe un motivo de hasta 500 caracteres."));
        return Map.of("success", true);
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> handleStatus(ResponseStatusException error) {
        return ResponseEntity.status(error.getStatusCode()).body(Map.of("error", error.getReason()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<Map<String, String>> handleInvalidBody() {
        return ResponseEntity.badRequest().body(Map.of("error", "Envía un objeto JSON válido."));
    }

    private String requiredText(String value, int maxLength, String message) {
        if (value == null || value.isBlank() || value.strip().length() > maxLength) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, message);
        }
        return value.strip();
    }

    private UUID parseKey(String rawKey) {
        if (rawKey != null && rawKey.length() == 36) {
            try {
                return UUID.fromString(rawKey);
            } catch (IllegalArgumentException ignored) {
                // Use the same response as a missing key.
            }
        }
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Se requiere una clave de registro UUID.");
    }

    record MovementRequest(String studentId, String type) {}

    record VoidRequest(String reason) {}
}
