# 두 단계 빌드: gradle로 jar를 만들고, 실행 이미지에는 JRE와 jar만 둔다.
FROM gradle:9-jdk21 AS build
WORKDIR /app
COPY settings.gradle build.gradle ./
COPY src ./src
# 테스트는 이미지 밖에서 ./gradlew test 로 돌린다
RUN gradle bootJar -x test --no-daemon

FROM eclipse-temurin:21-jre
WORKDIR /app
# root가 아닌 계정으로 띄운다
RUN useradd --system --no-create-home app
COPY --from=build /app/build/libs/*.jar app.jar
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
