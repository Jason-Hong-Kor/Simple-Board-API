# 미니 프로젝트

- 개발은 Git을 사용해 주세요.

---

## 내용

### API 명세서

게시판 서비스를 제공하기 위한 API 명세서입니다.

- **계정 API**
  - **SignUp** : 계정 정보(fullname, email, password)를 입력 받아 계정을 생성합니다.
  - **Login** : email, password를 입력 받아 계정에 로그인하고, 해당 로그인 세션의 access token을 반환합니다.
  - **Logout** : 현재 로그인 세션을 로그아웃 합니다..
- **게시판 API**
  - **Create** : name, public (boolean)을 입력 받아 게시판을 생성합니다. name은 unique해야합니다. public이 true이면 전체 로그인 된 유저에게 공개, public이 false이면 생성자에게만 공개되는 게시판입니다.
  - **Update** : 게시판 id, name, public을 입력 받아 해당 게시판의 name, public을 수정합니다. 타 유저가 생성한 게시판은 수정할 수 없습니다.
  - **Delete** : 게시판 id를 입력 받아 해당 게시판을 삭제합니다. 타 유저가 생성한 게시판은 삭제할 수 없습니다.
  - **Get** : 게시판 id를 입력 받아 게시판을 조회합니다. 본인이 생성하거나, 전체 공개된 게시판을 조회할 수 있습니다.
  - **List** : 게시판 목록을 조회합니다. 본인이 생성하거나, 전체 공개된 게시판을 조회할 수 있습니다. 게시판 목록은 해당 게시판에 작성된 게시글의 갯수 순으로 정렬 가능해야 합니다.
- **게시글 API**
  - **Create** : 게시판 id, title, content를 입력 받아 게시글을 생성합니다. 본인이 조회할 수 있는 게시판의 id 만 사용이 가능합니다.
  - **Update** : 게시글 id, title, content을 입력 받아 해당 게시글의 title, content를 수정합니다. 타 유저가 생성한 게시글은 수정할 수 없습니다.
  - **Delete** : 게시글 id를 입력 받아 해당 게시글을 삭제합니다. 타 유저가 생성한 게시글은 삭제할 수 없습니다.
  - **Get** : 게시글 id를 입력 받아 게시글을 조회합니다. 본인이 생성하거나, 전체 공개된 게시판의 게시글을 조회할 수 있습니다.
  - **List** : 게시판 id을 입력 받아 해당 게시판에 있는 게시글 목록을 조회합니다. 본인이 조회할 수 있는 게시판의 id 만 사용이 가능합니다.

### 주의사항

아래의 주의사항을 참고하여 API 서버를 만들어주시기 바랍니다.

- 각각의 API에 대한 권한 체크를 명세서에 맞게 구현해주세요.
- List API는 반드시 pagination을 구현해야 합니다. 어떤 방식의 pagination 방법 (e.g. limit/offset, cursor, etc.)을 구현할지는 자유롭게 결정하시면 됩니다.
- 모든 API 구현에 있어 코드 가독성과 **효율성(성능)** 에 주의하며 구현해주세요.
- 이후 면접이 진행될 경우 모든 Design Choice에 대해 왜 그런 방향으로 결정하게 되었는지 질문이 있을 수 있습니다. 이 점에 유의하며 코드를 작성해주세요.

### 구현 환경

아래 환경을 이용해서 API 서버를 만들어주시기 바랍니다.

- 프로그래밍 언어 : Python 3 (3.10 이상)
- 서버 프레임워크 : fastapi
- ORM : sqlalchemy
- DB : postgresql 13+
- Cache (세션 저장용도) : Redis

아래의 docker-compose 환경을 참고해 주세요.

```yaml
# docker-compose.yml
version: '3'
services:
    postgres:
        image: postgres:13
        environment:
            - POSTGRES_DB=developer
            - POSTGRES_USER=developer
            - POSTGRES_PASSWORD=devpassword
        volumes:
            - postgres-data:/var/lib/postgresql/data
        ports:
            - "127.0.0.1:25000:5432"
    redis:
        image: redis:latest
        ports:
            - "127.0.0.1:25100:6379"
        command: redis-server --save ""

volumes:
    postgres-data:
        driver: local
```

---
