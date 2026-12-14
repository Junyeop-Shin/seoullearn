package com.seoullearn.mentor.unanswered;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

/** 답 못 한 질문 모음 테이블(unanswered_question) 접근. */
public interface UnansweredQuestionRepository extends JpaRepository<UnansweredQuestion, Long> {

    List<UnansweredQuestion> findTop1000ByOrderByCreatedOnDescIdDesc();
}
