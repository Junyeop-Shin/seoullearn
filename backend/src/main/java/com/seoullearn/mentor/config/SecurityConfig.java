package com.seoullearn.mentor.config;

import jakarta.servlet.http.HttpServletResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.annotation.authentication.configuration.AuthenticationConfiguration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

/**
 * 세션 쿠키 로그인. 화면(Vue)은 같은 출처의 /api로만 요청한다.
 * CSRF는 쿠키(XSRF-TOKEN) → 헤더(X-XSRF-TOKEN) 방식으로 막는다.
 * 폼 로그인과 기본 인증은 끈다: 로그인은 AuthController가 JSON으로 받는다.
 */
@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http, SecurityContextRepository contextRepository) throws Exception {
        http
                .csrf(csrf -> csrf.spa())
                .securityContext(c -> c.securityContextRepository(contextRepository))
                .authorizeHttpRequests(auth -> auth
                        // 로그인 전에 쓰는 것만 연다. /api 밖의 경로는 모두 막는다 (화면 파일은 frontend의 nginx가 내준다)
                        .requestMatchers("/api/auth/csrf", "/api/auth/signup", "/api/auth/login", "/api/auth/reset-request", "/api/auth/reset").permitAll()
                        .requestMatchers("/api/admin/**").hasRole("ADMIN")
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().denyAll())
                .formLogin(f -> f.disable())
                .httpBasic(b -> b.disable())
                .logout(l -> l.logoutUrl("/api/auth/logout")
                        .logoutSuccessHandler(new HttpStatusReturningLogoutSuccessHandler(HttpStatus.NO_CONTENT)))
                // 로그인 화면으로 넘기지 않고 {detail} 오류를 돌려준다. 403은 권한이 없을 때와 CSRF 토큰이 없거나 낡았을 때 난다
                .exceptionHandling(e -> e
                        .authenticationEntryPoint((req, res, ex) -> writeError(res, HttpStatus.UNAUTHORIZED, "로그인이 필요합니다. 다시 로그인해 주세요."))
                        .accessDeniedHandler((req, res, ex) -> writeError(res, HttpStatus.FORBIDDEN, "요청을 처리할 수 없습니다. 화면을 새로 고친 뒤 다시 시도해 주세요.")));
        return http.build();
    }

    private static void writeError(HttpServletResponse res, HttpStatus status, String detail) throws java.io.IOException {
        res.setStatus(status.value());
        res.setContentType(MediaType.APPLICATION_JSON_VALUE);
        res.setCharacterEncoding(StandardCharsets.UTF_8.name());
        res.getWriter().write("{\"detail\": \"" + detail + "\"}");
    }

    /** 시각을 쓰는 곳(로그인 실패 제한, 재설정 주소 만료, 동의 일시)은 이 시계를 받는다. 테스트는 직접 움직이는 시계로 바꿔 끼운다. */
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    /** 로그인 정보를 세션에 두는 저장소. AuthController.login이 같은 것으로 저장해야 다음 요청에서 읽힌다. */
    @Bean
    SecurityContextRepository securityContextRepository() {
        return new HttpSessionSecurityContextRepository();
    }

    @Bean
    AuthenticationManager authenticationManager(AuthenticationConfiguration config) throws Exception {
        return config.getAuthenticationManager();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder(); // 기본 bcrypt
    }
}
