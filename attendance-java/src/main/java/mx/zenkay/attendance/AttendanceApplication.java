package mx.zenkay.attendance;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@SpringBootApplication
public class AttendanceApplication {
    public static void main(String[] args) {
        SpringApplication.run(AttendanceApplication.class, args);
    }

    @Bean
    WebMvcConfigurer attendanceCors(@Value("${zenkay.allowed-origins}") String origins,
                                    @Value("${zenkay.local-auth}") boolean localAuth,
                                    @Value("${zenkay.lan-origin}") String lanOrigin) {
        return new WebMvcConfigurer() {
            @Override
            public void addCorsMappings(CorsRegistry registry) {
                registry.addMapping("/api/manual-attendance/**")
                        .allowedOrigins(localAuth ? AttendanceAccess.localOrigins(lanOrigin).toArray(String[]::new)
                                : origins.strip().split("\\s*,\\s*"))
                        .allowCredentials(localAuth)
                        .allowedMethods("POST")
                        .allowedHeaders("Authorization", "Content-Type", "Idempotency-Key");
            }
        };
    }
}
