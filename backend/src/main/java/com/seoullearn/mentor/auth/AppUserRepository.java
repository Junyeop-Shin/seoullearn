package com.seoullearn.mentor.auth;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

/** 회원 테이블(app_user) 접근. */
public interface AppUserRepository extends JpaRepository<AppUser, Long> {

    Optional<AppUser> findByUsername(String username);

    boolean existsByUsername(String username);

    /** 회원 탈퇴에서 쓴다. 트랜잭션 안에서 불러야 한다 (AuthController.withdraw). */
    long deleteByUsername(String username);
}
