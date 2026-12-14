package com.seoullearn.mentor.auth;

/** 역할. MENTOR는 가입으로, ADMIN은 환경 변수로만 만든다 (AdminSeeder). /api/admin/** 은 ADMIN만 쓴다. */
public enum Role {
    MENTOR,
    ADMIN
}
