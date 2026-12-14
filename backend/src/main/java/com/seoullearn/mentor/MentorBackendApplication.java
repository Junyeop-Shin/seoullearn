package com.seoullearn.mentor;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/**
 * 서울런 멘토 업무 지원 백엔드: 로그인·역할, 양식 스키마와 서식 파일 제공, AI 서버 중계, 협약 장소 자료, 답 못 한 질문 모음(관리자).
 * 멘티 정보와 중계하는 본문은 저장하지 않는다. 화면 파일은 frontend(nginx)가 내주고 여기는 /api만 맡는다.
 */
@SpringBootApplication
@ConfigurationPropertiesScan
public class MentorBackendApplication {

    public static void main(String[] args) {
        SpringApplication.run(MentorBackendApplication.class, args);
    }
}
