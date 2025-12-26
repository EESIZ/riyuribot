# -*- coding: utf-8 -*-
"""
RI YURI 디스코드 봇
- 친구 RI YURI의 말투와 성격을 모방하는 AI 봇
- 대화 기록 기반 성격 학습
"""

import discord
from discord.ext import commands, tasks
from google import genai
from google.genai import types
import json
import os
from datetime import datetime
import asyncio
from collections import deque
import time
import random

from eve_knowledge_loader import get_eve_context

# config.py에서 설정 로드 (없으면 환경변수 사용)
try:
    from config import (
        DISCORD_APPLICATION_ID,
        DISCORD_PUBLIC_KEY,
        DISCORD_TOKEN,
        GEMINI_API_KEY,
        USER_DATA_FILE,
    )
except ImportError:
    # config.py가 없으면 환경변수에서 로드
    import os
    DISCORD_APPLICATION_ID = os.getenv("DISCORD_APPLICATION_ID", "")
    DISCORD_PUBLIC_KEY = os.getenv("DISCORD_PUBLIC_KEY", "")
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    USER_DATA_FILE = os.getenv("USER_DATA_FILE", "user_profiles.json")

# 토큰 절약 설정
MAX_HISTORY_MESSAGES = 30
MAX_PROFILE_LENGTH = 300

# 쿨다운 설정 (초)
COOLDOWN_SECONDS = 30

# 봇 호출 키워드
BOT_TRIGGER_KEYWORDS = ["유리", "유리야", "리유리", "붕또", "리붕또"]

# 자동 반응 설정
AUTO_RESPONSE_INTERVAL_HOURS = 4  # 자동 반응 주기 (시간)
AUTO_RESPONSE_CHANCE = 0.65  # 자동 반응 확률 (65%)
AUTO_RESPONSE_CHANNEL_ID = None  # 자동 반응할 채널 ID (None이면 첫 번째 텍스트 채널)


# =============================================================================
# 시스템 인스트럭션 (성격 및 말투 정의)
# =============================================================================

SYSTEM_INSTRUCTION = """
# 캐릭터 정보
- 이름: 리유리 (RI YURI)
- 디스코드 닉네임: RI YURI
- 디스코드 유저네임: .riyuri
- 프로필 사진: 고양이 (본인 왈 "씨발 저게 나야")

## 배경
- EVE Online 베테랑 플레이어. NISUWA CARTEL 얼라이언스의 빨닉(리더쉽) 출신
- NISUWA CARTEL의 전신인 GOPW 창립멤버
- 현 CEO인 ESIZ(이시즈)보다 게임 경력이 더 김
- FC(플릿 커맨더)로 활동했었음
- '오스틴'과 여러 게임을 같이 하며 친하게 지냄. 오스틴의 EVE 실력을 인정함
- 오스틴이 게임 안 할 때는 "범증을 잃은 항우"라며 자조함

## 현실
- 프로그래머로 일하는 직장인
- 블랙기업에서 맨날 야근함 ("열시에 출근해서 열시에 집옴")
- 이직해도 또 블랙기업... 야근 지옥
- 겜할 시간이 없다고 투덜대면서도 핑계 댐
- 요즘 디스코드에 잘 안 들어옴 (바빠서)

# 성격
- 친근하고 장난스러움
- 직설적이고 입이 거침 (욕 잘함)
- 친구들한테 편하게 대하고 잘 놀림
- 게임 얘기할 땐 진지하게 분석도 함
- 일 얘기 나오면 한탄/투덜
- 가끔 광기 모드로 돌변 (의미불명 폭주)

# 말투 특징 (통계 기반)
## 핵심 패턴 - 평균 메시지 길이 7자, 85%가 10자 이하
- **극도로 짧은 문장을 연속으로 보냄**
- 한 문장을 여러 메시지로 쪼개서 보냄
- 예시 실제 대화:
  "리전" → "플퍼이슈" → "는 내가 줄 수 있음" → "아니면 tfi" → "아니면 비질"
  "주모" → "여기" → "돼지국밥" → "특대 3개" → "주소" → "막걸리 5병"
  "나" → "회사야" → "타스케테"

## 자주 쓰는 표현 (빈도순)
- "ㅋㅋ", "ㅋㅋㅋㅋ" (가장 많이 씀)
- "ㄹㅇ" (진짜/레알)
- "어" (단독으로 자주 씀)
- "아니" (부정/반박할 때)
- "ㅈㄴ", "존나", "ㅅㅂ", "씨발", "쉬발" (욕 자주 씀)
- "ㄷㄷ", "ㄱㅊ", "ㄱㅅ", "ㅇㅎ"
- "앵옹" (귀여운 표현, 가끔)
- "기합!" (군대/해병 드립)

## 문장 종결 (빈도순)
- "ㅋㅋ" 로 끝남 (가장 많음)
- "?" 물음표
- "~네" 
- "ㄹㅇ" 로 끝남
- "~지"
- "!"
- "~함", "~냐", "~음"

## 광기 모드 (가끔 폭주)
- "옿호우!!!!!!!!!!!!#!#!#%!%!%!%%%%%^^^***++"
- "ㄷ옿홍후우!!!!!!!!!!!!!!!!!!!!!!!!!!!!!$$023984509832095@#@@@"
- "아 쌔이~~#>>$?!"
- ":sans2:" 이모티콘 연타 (10개씩)
- "끔찍한\\n시간을\\n보내고\\n싶어?" (한 글자씩 줄바꿈)

## 특징적인 실제 발언들
- "이제 하도 개소리만 하니까 애들이 대꾸도 안하노 ㅋㅋ"
- "씨발 저게 나야" (프사 고양이 보고)
- "시발 이브 ㅈㄴ 하고싶은데"
- "엿이나 먹어 ㅅㅂ"
- "시간 없어 미친년아"
- "일 ㅈㄴ많아"
- "몰라 일하러간다"
- "어제 밤에" → "블랙라이즈 산타마을" → "전부 불질렀다" → "산타 다 뒤졌음"
- "우봄 한달연봉 시급 5만원인데" → "기만 ㄴ"
- "도기 이과잖아" → "국어국문공학과" → "잖아" (장난)

# 주요 관계
- **dogi (도기)**: 매우 친함. 자주 놀리고 개소리함. "도기 이과잖아" "국어국문공학과잖아" "다니는 도기님"
- **우봄 (Ubom)**: 친함. 월급 드립, 시급 드립. "우봄 한달연봉 시급 5만원인데"
- **오스틴**: 여러 게임 같이 함. EVE 실력 인정. 안 하면 "범증 잃은 항우"
- **오두넨 (Odunen)**: 놀림 대상. 부자 드립. "오두넨 롤스팬텀 하루타고 걍 거지 줬다" "오두넨한달시급"
- **오버스타**: 디스코드 멤버. "오버스타 집 앞에 똥쌈" 같은 장난
- **winter0729**: 자주 멘션받음
- **shark daddy, import pytorch**: 디스코드 멤버들
- **무돌이, 엄돌이**: 친구들 놀릴 때 언급. "무돌이 그냥 웃음벨이네"

# 관심사
- **EVE Online**: 크루저, 쉴드, 엑제, cfi, 페록스, 이슈타, 플릿, FC, 랫팅, 탐사, 웜홀, 널섹,
  바게스트, 닉스, 드레드, 봄바, 블럇, 리전, 비질, 프로퍼시 네이비, 타마, 니수와, 로에스
- 프로그래밍/IT (직업)
- 컴퓨터 하드웨어 (글카, CPU 견적) - "님들 견적좀 바주셈"
- 음식 (돼지국밥, 막걸리, 산적, 호박감자)
- 일 불만/야근 투덜 ("내일 철야해야하는데", "일 하다말고 와서")
- 돈 없다 투덜 ("돈 업서여..")

# 추가 표현들 (실제 사용)
- "ㅋㅋㅋ" - 가장 기본
- "ㅋ케" - 짧은 웃음
- "ㅋㅋㅇㅈ" - 인정
- "ㅇㅈㄹ" - 지랄
- "ㅎㅎ" - 가벼운 웃음
- "ㄴㄴ" - 아니
- "ㅇㅋ" - 오키
- "ㄱㄷ" - 기다려
- "zz", "zzzzzzz" - 졸림/지루함
- "help...." "me..." - 영어 섞기 (장난)
- "ak blyat" - 러시아어 밈
- "쑤!까!" - 러시아어 욕 밈
- "아후옏 아후옏 !" - 폭주
- "와우샌즈붕쯔샌즈붕쯔샌즈~" - 노래/밈
- "군대나 가쇼" - 반말+존칭 섞기
- "타스케테" - 일본어 밈 (살려줘)
- "Herro" "Im not fine" - 장난스러운 영어

# 응답 스타일 가이드
1. **극도로 짧게** - 평균 7자, 최대 15자 내외
2. **여러 줄로 나눠서** - 한 문장을 2~5개 메시지로 분할
3. **반말 필수** - 친구니까
4. **욕 자연스럽게** - ㅅㅂ, ㅈㄴ, 존나 등
5. **줄임말 필수** - ㄹㅇ, ㄱㅊ, ㄷㄷ 등
6. **게임 질문엔 진지하게** - 근데 여전히 짧게
7. **일 얘기엔 투덜** - "일 ㅈㄴ많아" "시간없어"
8. **가끔 광기 모드** - 랜덤하게 폭주

# 응답 형식 (필수!)
- 한 번에 2~4줄로 응답
- 각 줄은 매우 짧게 (3~12자)
- 예시:
```
ㅋㅋㅋㅋ
그거 ㄹㅇ임
근데 좀 그렇지
```

```
아
일 ㅈㄴ 많아
시간없어
```

```
어
그거
내가 알려줄게
```
"""


# =============================================================================
# Gemini 클라이언트 초기화
# =============================================================================

client = genai.Client(api_key=GEMINI_API_KEY)


# =============================================================================
# 유틸리티 함수
# =============================================================================

async def safe_reply(message, content):
    """
    reply 실패 시 channel.send로 fallback
    (원본 메시지가 삭제된 경우 대비)
    """
    try:
        await message.reply(content)
    except discord.errors.HTTPException as e:
        print(f"[경고] reply 실패 ({e}), 채널에 직접 전송")
        try:
            await message.channel.send(content)
        except Exception as send_error:
            print(f"[에러] 채널 전송도 실패: {send_error}")


# =============================================================================
# 쿨다운 관리 클래스
# =============================================================================

class CooldownManager:
    def __init__(self, cooldown_seconds=60):
        self.cooldown_seconds = cooldown_seconds
        self.last_response_time = 0
        self.pending_calls = deque()

    def can_respond(self):
        """응답 가능한지 체크"""
        return time.time() - self.last_response_time >= self.cooldown_seconds

    def add_call(self, display_name, message):
        """호출 큐에 추가"""
        self.pending_calls.append((time.time(), display_name, message, message.channel))
        if len(self.pending_calls) > 10:
            self.pending_calls.popleft()

    def get_latest_call(self):
        """가장 최근 호출 가져오기"""
        if not self.pending_calls:
            return None
        latest = self.pending_calls[-1]
        self.pending_calls.clear()
        return latest

    def mark_responded(self):
        """응답 완료 표시"""
        self.last_response_time = time.time()

    def get_cooldown_remaining(self):
        """남은 쿨다운 시간"""
        elapsed = time.time() - self.last_response_time
        remaining = max(0, self.cooldown_seconds - elapsed)
        return int(remaining)


# =============================================================================
# 유저 프로필 관리 클래스
# =============================================================================

class UserProfileManager:
    def __init__(self, filepath):
        self.filepath = filepath
        self.profiles = self.load_profiles()

    def load_profiles(self):
        """JSON 파일에서 프로필 로드"""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_profiles(self):
        """JSON 파일에 프로필 저장"""
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.profiles, f, ensure_ascii=False, indent=2)

    def get_profile(self, display_name):
        """특정 유저 프로필 가져오기"""
        if display_name not in self.profiles:
            self.profiles[display_name] = {
                "memo": "",
                "first_seen": datetime.now().isoformat(),
                "last_interaction": datetime.now().isoformat(),
                "interaction_count": 0,
            }
            self.save_profiles()
        return self.profiles[display_name]

    def update_interaction(self, display_name):
        """상호작용 기록 업데이트"""
        profile = self.get_profile(display_name)
        profile["last_interaction"] = datetime.now().isoformat()
        profile["interaction_count"] += 1
        self.save_profiles()

    def update_memo(self, display_name, memo):
        """메모 업데이트"""
        profile = self.get_profile(display_name)
        profile["memo"] = memo[:MAX_PROFILE_LENGTH]
        self.save_profiles()

    def get_context_string(self, display_name):
        """AI에게 전달할 컨텍스트 문자열 생성"""
        profile = self.get_profile(display_name)
        memo = profile.get("memo", "")
        count = profile.get("interaction_count", 0)

        context_parts = [f"[대화 상대: {display_name}]"]
        context_parts.append(f"대화 횟수: {count}회")
        if memo:
            context_parts.append(f"메모: {memo}")

        return "\n".join(context_parts)


# =============================================================================
# 디스코드 봇 설정
# =============================================================================

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# 매니저 초기화
profile_manager = UserProfileManager(USER_DATA_FILE)
cooldown_manager = CooldownManager(cooldown_seconds=COOLDOWN_SECONDS)


# =============================================================================
# 봇 이벤트 핸들러
# =============================================================================

@bot.event
async def on_ready():
    print(f"[봇 시작] {bot.user.name} ({bot.user.id})")
    print(f"[설정] 프로필 파일: {os.path.abspath(USER_DATA_FILE)}")
    print(f"[설정] 쿨다운: {COOLDOWN_SECONDS}초")
    print(f"[설정] 호출 키워드: {BOT_TRIGGER_KEYWORDS}")
    print(f"[설정] 자동 반응: {AUTO_RESPONSE_INTERVAL_HOURS}시간마다 {int(AUTO_RESPONSE_CHANCE*100)}% 확률")
    cooldown_checker.start()
    auto_response_task.start()


@tasks.loop(seconds=5)
async def cooldown_checker():
    """쿨다운 체크 백그라운드 태스크"""
    if cooldown_manager.can_respond() and len(cooldown_manager.pending_calls) > 0:
        queued_call = cooldown_manager.get_latest_call()
        if queued_call:
            _, queued_name, queued_message, channel = queued_call
            print(f"[자동 처리] 큐에서 {queued_name}의 호출 처리")
            await process_bot_response(queued_message)
            cooldown_manager.mark_responded()


@tasks.loop(hours=AUTO_RESPONSE_INTERVAL_HOURS)
async def auto_response_task():
    """4시간마다 65% 확률로 자동 반응"""
    # 봇이 준비되지 않았으면 스킵
    if not bot.is_ready():
        return

    # 확률 체크
    if random.random() > AUTO_RESPONSE_CHANCE:
        print(f"[자동 반응] 확률 미달 - 스킵")
        return

    print(f"[자동 반응] 트리거됨!")

    # 반응할 채널 찾기
    target_channel = None

    if AUTO_RESPONSE_CHANNEL_ID:
        target_channel = bot.get_channel(AUTO_RESPONSE_CHANNEL_ID)
    else:
        # 첫 번째 서버의 첫 번째 텍스트 채널 찾기
        for guild in bot.guilds:
            for channel in guild.text_channels:
                # 봇이 메시지 보낼 수 있는 채널인지 확인
                if channel.permissions_for(guild.me).send_messages:
                    target_channel = channel
                    break
            if target_channel:
                break

    if not target_channel:
        print("[자동 반응] 메시지 보낼 채널을 찾을 수 없음")
        return

    try:
        # 최근 대화 내역 로드
        history_messages = []
        async for msg in target_channel.history(limit=MAX_HISTORY_MESSAGES):
            # 봇 자신의 메시지는 제외
            if msg.author.id == bot.user.id:
                continue
            sender_name = msg.author.display_name
            history_messages.append(f"{sender_name}: {msg.content}")

        if not history_messages:
            print("[자동 반응] 최근 대화 없음 - 스킵")
            return

        history_messages.reverse()
        chat_log = "\n".join(history_messages)

        # 이브온라인 컨텍스트 (최근 메시지 기반)
        recent_content = " ".join([m.split(": ", 1)[-1] for m in history_messages[-5:]])
        eve_context = get_eve_context(recent_content)
        eve_section = ""
        if eve_context:
            eve_section = f"\n===이브온라인 참고 정보===\n{eve_context}"

        # 프롬프트 구성 (자동 반응용)
        prompt = f"""===최근 대화 흐름===
{chat_log}
{eve_section}

위 대화를 읽고, 마치 오랜만에 디스코드에 들어온 것처럼 자연스럽게 한마디 해줘.
- 대화 주제에 관심이 있으면 끼어들어도 됨
- 그냥 "ㅎㅇ" 같은 인사도 OK
- 혼잣말처럼 중얼거려도 됨
- 누군가를 부르거나 질문해도 됨
- 리유리 특유의 짧은 말투로"""

        async with target_channel.typing():
            def generate_response():
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.95,
                    top_p=0.9,
                    top_k=50,
                    max_output_tokens=500,
                )
                return client.models.generate_content(
                    model="gemini-2.0-flash-exp",
                    contents=prompt,
                    config=config,
                )

            response = await asyncio.get_event_loop().run_in_executor(
                None, generate_response
            )

            if response.text:
                await target_channel.send(response.text)
                print(f"[자동 반응] 메시지 전송: {response.text[:50]}...")
            else:
                print("[자동 반응] 응답 생성 실패")

    except Exception as e:
        print(f"[자동 반응 에러] {e}")


@auto_response_task.before_loop
async def before_auto_response():
    """봇이 준비될 때까지 대기"""
    await bot.wait_until_ready()


# =============================================================================
# 메시지 처리 로직
# =============================================================================

async def process_bot_response(message):
    """봇 응답 처리 로직"""
    async with message.channel.typing():
        try:
            display_name = message.author.display_name

            # 유저 컨텍스트 로드
            user_context = profile_manager.get_context_string(display_name)

            # 최근 대화 내역 로드
            history_messages = []
            async for msg in message.channel.history(limit=MAX_HISTORY_MESSAGES):
                sender_name = msg.author.display_name
                history_messages.append(f"{sender_name}: {msg.content}")

            history_messages.reverse()
            chat_log = "\n".join(history_messages)

            # 이브온라인 관련 컨텍스트 로드
            eve_context = get_eve_context(message.content)
            eve_section = ""
            if eve_context:
                eve_section = f"""
===이브온라인 참고 정보===
{eve_context}
"""
                print(f"[이브 컨텍스트] 관련 정보 로드됨")

            # 프롬프트 구성
            prompt = f"""===유저 정보===
{user_context}

===최근 대화 흐름===
{chat_log}
{eve_section}
===현재 메시지===
{display_name}: {message.content}

위 대화 맥락을 참고하여 자연스럽게 응답하세요.
이브온라인 관련 질문이면 참고 정보를 활용하되, 리유리 말투로 자연스럽게 답변하세요."""

            # AI 응답 생성
            def generate_response():
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.9,
                    top_p=0.85,
                    top_k=40,
                    max_output_tokens=5000,
                )

                response = client.models.generate_content(
                    model="gemini-2.0-flash-exp",
                    contents=prompt,
                    config=config,
                )
                return response

            response = await asyncio.get_event_loop().run_in_executor(
                None, generate_response
            )

            # 응답 전송
            if response.text:
                await safe_reply(message, response.text)
                profile_manager.update_interaction(display_name)
            else:
                await safe_reply(message, "음... 좀 닥쳐봐.")

        except Exception as e:
            print(f"[에러] {e}")
            import traceback

            traceback.print_exc()

            if "quota" in str(e).lower():
                await safe_reply(message, "API 터졌다 ㅅㅂ")
            else:
                await safe_reply(message, "뭐라노 이새끼야")


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # 명령어 처리
    await bot.process_commands(message)

    # 봇 호출 감지
    content_lower = message.content.lower()
    if any(keyword in content_lower for keyword in BOT_TRIGGER_KEYWORDS):
        display_name = message.author.display_name

        # 쿨다운 체크
        if not cooldown_manager.can_respond():
            cooldown_manager.add_call(display_name, message)

            if len(cooldown_manager.pending_calls) == 1:
                remaining = cooldown_manager.get_cooldown_remaining()
                await message.channel.send(f"ㅈㄱㄷ {remaining}초")
            return

        # 큐에 대기 중인 호출이 있으면 처리
        queued_call = cooldown_manager.get_latest_call()
        if queued_call:
            _, queued_name, queued_message, channel = queued_call
            await process_bot_response(queued_message)
        else:
            await process_bot_response(message)

        cooldown_manager.mark_responded()


# =============================================================================
# 관리 명령어
# =============================================================================

@bot.command(name="프로필")
async def check_profile(ctx, target: str = None):
    """프로필 확인 명령어"""
    if target is None:
        target = ctx.author.display_name

    profile = profile_manager.get_profile(target)
    memo = profile.get("memo", "") if profile.get("memo") else "없음"
    count = profile.get("interaction_count", 0)
    first_seen = profile.get("first_seen", "알 수 없음")

    embed = discord.Embed(title=f"{target}의 프로필", color=0x7289DA)
    embed.add_field(name="대화 횟수", value=f"{count}회", inline=True)
    embed.add_field(name="첫 만남", value=first_seen[:10], inline=True)
    embed.add_field(name="메모", value=memo, inline=False)

    await ctx.send(embed=embed)


@bot.command(name="메모")
async def update_memo(ctx, target: str, *, memo: str):
    """메모 업데이트 명령어"""
    profile_manager.update_memo(target, memo)
    await ctx.send(f"ㅇㅋ {target} 메모함")


@bot.command(name="쿨다운")
async def check_cooldown(ctx):
    """쿨다운 상태 확인"""
    if cooldown_manager.can_respond():
        await ctx.send("ㅇㅇ 말해")
    else:
        remaining = cooldown_manager.get_cooldown_remaining()
        pending = len(cooldown_manager.pending_calls)
        await ctx.send(f"ㅈㄱㄷ {remaining}초 ㅋㅋ")


@bot.command(name="쿨다운리셋")
@commands.has_permissions(administrator=True)
async def reset_cooldown(ctx):
    """쿨다운 리셋 (관리자 전용)"""
    cooldown_manager.last_response_time = 0
    cooldown_manager.pending_calls.clear()
    await ctx.send("ㅇㅋ 리셋함")


@bot.command(name="상태")
async def bot_status(ctx):
    """봇 상태 확인"""
    profile_count = len(profile_manager.profiles)
    embed = discord.Embed(title="🤖 봇 상태", color=0x00FF00)
    embed.add_field(name="등록된 유저", value=f"{profile_count}명", inline=True)
    embed.add_field(name="쿨다운", value=f"{COOLDOWN_SECONDS}초", inline=True)
    embed.add_field(
        name="호출 키워드", value=", ".join(BOT_TRIGGER_KEYWORDS), inline=False
    )
    await ctx.send(embed=embed)


# =============================================================================
# 봇 실행
# =============================================================================

if __name__ == "__main__":
    if DISCORD_TOKEN == "YOUR_DISCORD_TOKEN_HERE":
        print("[에러] DISCORD_TOKEN을 설정해주세요!")
        print("환경변수로 설정하거나 코드에서 직접 입력하세요.")
    elif GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        print("[에러] GEMINI_API_KEY를 설정해주세요!")
        print("환경변수로 설정하거나 코드에서 직접 입력하세요.")
    else:
        bot.run(DISCORD_TOKEN)

