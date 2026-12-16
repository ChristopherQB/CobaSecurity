package mx.zenkay.attendance;

import java.time.Duration;
import java.util.Set;

import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

@Component
class AttendanceAccess {
    private final RestClient client;
    private final String schoolId;
    private final boolean localAuth;
    private final Set<String> localOrigins;

    AttendanceAccess(@Value("${zenkay.auth-api}") String baseUrl,
                     @Value("${zenkay.school-id}") String schoolId,
                     @Value("${zenkay.local-auth}") boolean localAuth,
                     @Value("${zenkay.lan-origin}") String lanOrigin) {
        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(Duration.ofSeconds(3));
        requestFactory.setReadTimeout(Duration.ofSeconds(10));
        this.client = RestClient.builder().baseUrl(baseUrl).requestFactory(requestFactory).build();
        this.schoolId = schoolId;
        this.localAuth = localAuth;
        this.localOrigins = localOrigins(lanOrigin);
    }

    static Set<String> localOrigins(String lanOrigin) {
        String configured = lanOrigin.strip().replaceAll("/+$", "");
        return configured.isEmpty() ? Set.of("http://127.0.0.1:9002", "http://localhost:9002") : Set.of(configured);
    }

    Actor require(HttpServletRequest request, boolean adminOnly) {
        var credential = client.get().uri("/api/me");
        if (localAuth) {
            String origin = request.getHeader(HttpHeaders.ORIGIN);
            if (origin == null || !localOrigins.contains(origin)) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Usa la interfaz local para registrar asistencia.");
            }
            credential.header(HttpHeaders.COOKIE, "zenkay_local=" + localToken(request.getCookies()));
        } else {
            String authorization = request.getHeader(HttpHeaders.AUTHORIZATION);
            if (authorization == null || !authorization.startsWith("Bearer ") || authorization.length() <= 7) {
                throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Inicia sesión para continuar.");
            }
            credential.header(HttpHeaders.AUTHORIZATION, authorization);
        }
        Profile profile;
        try {
            profile = credential.retrieve().body(Profile.class);
        } catch (RestClientResponseException error) {
            if (error.getStatusCode().value() == 401 || error.getStatusCode().value() == 403) {
                throw new ResponseStatusException(error.getStatusCode(), "Acceso no autorizado.");
            }
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "No se pudo comprobar el acceso.");
        } catch (RestClientException error) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "No se pudo comprobar el acceso.");
        }

        if (profile == null || !profile.allowed() || !schoolId.equals(profile.schoolId())
                || profile.uid() == null || profile.uid().isBlank()
                || !("admin".equals(profile.role()) || (!adminOnly && "staff".equals(profile.role())))) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tu cuenta no tiene permiso para esta operación.");
        }
        return new Actor(profile.uid(), schoolId);
    }

    private String localToken(Cookie[] cookies) {
        if (cookies != null) {
            for (var cookie : cookies) {
                if ("zenkay_local".equals(cookie.getName()) && cookie.getValue().matches("[A-Za-z0-9_-]{43}")) {
                    return cookie.getValue();
                }
            }
        }
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Inicia sesión local para continuar.");
    }

    record Actor(String uid, String schoolId) {}

    private record Profile(String uid, String schoolId, String role, boolean allowed) {}
}
