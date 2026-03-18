import streamlit as st
from openai import OpenAI
import json
import re
import time

# ==================== 配置与常量 ====================
if "qwen" not in st.secrets:
    st.error("❌ Configuration Error: Please configure [qwen] api_key and model_name in .streamlit/secrets.toml")
    st.stop()

API_KEY = st.secrets["qwen"]["api_key"]
MODEL_NAME = st.secrets["qwen"]["model_name"]

client = OpenAI(
    api_key=API_KEY,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

# 通关积分阈值配置 (保底机制)
STAGE_SCORE_THRESHOLDS = {
    "greeting": 6,
    "ordering": 10,
    "payment": 8
}

# 多语言字典 (UI Texts)
I18N = {
    "zh": {
        "title": "🥟 LinguaQuest: 粤韵茶楼",
        "start_title": "欢迎加入粤韵之旅！",
        "start_desc": "选择语言开始学习粤语和文化。",
        "btn_zh": "🇨🇳 普通话",
        "btn_en": "🇬🇧 English",
        "sidebar_status": "🎮 游戏状态",
        "sidebar_stage": "当前阶段",
        "sidebar_score": "总得分",
        "sidebar_stage_score": "本阶段进度分",
        "sidebar_vocab": "🎒 粤语笔记本",
        "sidebar_vocab_empty": "暂无词汇",
        "btn_reset": "🔄 重置游戏",
        "input_placeholder_zh": "输入粤语开始对话...",
        "input_placeholder_en": "Type in Cantonese...",
        "thinking": "正在思考...",
        "mission_label": "🎯 当前任务",
        "tip_label": "💡 文化小贴士",
        "vocab_label": "🎒 本轮秘籍",
        "success_msg": "🎉 恭喜完成 {scenario} 任务！",
        "next_level_btn": "前往下一个场景：{name} ({icon})",
        "celebration_title": "🎉 阶段完成！",
        "celebration_desc": "太棒了！你已成功完成 **{stage_name}** 阶段！\n准备迎接新的挑战吧！",
        "celebration_btn": "继续旅程 🚀",
        "score_boost_hint": "💡 提示：多互动积累积分也可以直接通关哦！",
        "missions": {
            "tea_house": {
                "greeting": "用粤语打招呼并请求入座。",
                "ordering": "点选至少两种经典点心，并了解其寓意。",
                "payment": "使用‘埋单’结账，并用一句祝福语道别。",
                "finished": "任务完成！"
            },
            "flower_market": {
                "greeting": "用粤语问候花姐，并表达买花意愿。",
                "ordering": "挑选一种年花，讨论其‘意头’。",
                "payment": "尝试用粤语砍价并道谢。",
                "finished": "任务完成！"
            },
            "arcade": {
                "greeting": "因避雨与陈伯寒暄。",
                "ordering": "参与关于天气或生活的闲聊。",
                "payment": "用‘得闲饮茶’告别。",
                "finished": "任务完成！"
            },
            "night_food": {
                "greeting": "进入大排档并坐下。",
                "ordering": "点一份有‘镬气’的宵夜并互动。",
                "payment": "结账并与老板‘饮杯’。",
                "finished": "任务完成！"
            }
        }
    },
    "en": {
        "title": "🥟 LinguaQuest: Cantonese Teahouse",
        "start_title": "Welcome to the Cantonese Journey!",
        "start_desc": "Select your language to start learning.",
        "btn_zh": "🇨🇳 普通话",
        "btn_en": "🇬🇧 English",
        "sidebar_status": "🎮 Game Status",
        "sidebar_stage": "Current Stage",
        "sidebar_score": "Total Score",
        "sidebar_stage_score": "Stage Progress Score",
        "sidebar_vocab": "🎒 Cantonese Notebook",
        "sidebar_vocab_empty": "No vocabulary yet",
        "btn_reset": "🔄 Reset Game",
        "input_placeholder_zh": "输入粤语开始对话...",
        "input_placeholder_en": "Type in Cantonese...",
        "thinking": "Thinking...",
        "mission_label": "🎯 Current Mission",
        "tip_label": "💡 Cultural Tip",
        "vocab_label": "🎒 Vocabulary Learned",
        "success_msg": "🎉 Congratulations! You completed the {scenario} mission!",
        "next_level_btn": "Next Scene: {name} ({icon})",
        "celebration_title": "🎉 Stage Completed!",
        "celebration_desc": "Awesome! You have successfully finished the **{stage_name}** stage!\nGet ready for the next challenge!",
        "celebration_btn": "Continue Journey 🚀",
        "score_boost_hint": "💡 Tip: Keep chatting to earn points and unlock the next stage even without keywords!",
        "missions": {
            "tea_house": {
                "greeting": "Greet in Cantonese and ask for a table.",
                "ordering": "Order two classic Dim Sum items and learn their meanings.",
                "payment": "Ask for the bill ('Maai Daan') and say a blessing.",
                "finished": "Mission Complete!"
            },
            "flower_market": {
                "greeting": "Greet Faa Jie and express interest in flowers.",
                "ordering": "Pick a flower and discuss its 'Yi Tau' (omen).",
                "payment": "Bargain ('Peng Di Dak M Dak?') and say thanks.",
                "finished": "Mission Complete!"
            },
            "arcade": {
                "greeting": "Take shelter from rain and chat with Chan Bo.",
                "ordering": "Engage in small talk about life.",
                "payment": "Say goodbye with 'Dak Haan Yam Cha'.",
                "finished": "Mission Complete!"
            },
            "night_food": {
                "greeting": "Enter the food stall and sit down.",
                "ordering": "Order a wok-hei snack and interact.",
                "payment": "Pay and propose a toast ('Yam Bui').",
                "finished": "Mission Complete!"
            }
        }
    }
}

# ==================== Session State 初始化 ====================
def init_session():
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'game_state' not in st.session_state:
        st.session_state.game_state = {
            "scenario": "tea_house",
            "stage": "greeting",
            "total_score": 0,
            "stage_score": 0,
            "learned_vocabulary": [],
            "current_npc": "Keung Gor",
            "language": None,
            "progress_tracker": {"items_ordered": 0, "meanings_discussed": False},
            "show_celebration": False,
            "last_completed_stage": None
        }
    if 'show_start_screen' not in st.session_state:
        st.session_state.show_start_screen = True

init_session()

# ==================== 场景配置 ====================
SCENARIOS = {
    "tea_house": {"name_zh": "茶楼", "name_en": "Teahouse", "npc_zh": "强哥", "npc_en": "Keung Gor", "icon": "🥟"},
    "flower_market": {"name_zh": "花市", "name_en": "Flower Market", "npc_zh": "花姐", "npc_en": "Faa Jie", "icon": "🌸"},
    "arcade": {"name_zh": "骑楼", "name_en": "Arcade Street", "npc_zh": "陈伯", "npc_en": "Chan Bo", "icon": "🏘️"},
    "night_food": {"name_zh": "大排档", "name_en": "Night Food Stall", "npc_zh": "老板", "npc_en": "Boss", "icon": "🍜"}
}

# ==================== 核心 Prompt 工程 ====================
def get_system_prompt(scenario, stage, lang, tracker, stage_score):
    s_info = SCENARIOS[scenario]
    npc_name = s_info[f"npc_{lang}"]
    threshold = STAGE_SCORE_THRESHOLDS.get(stage, 10)
    
    hint = ""
    if stage_score >= threshold - 4 and stage != "finished":
        hint = f"User is close to unlocking the next stage by points (Current: {stage_score}, Threshold: {threshold}). Encourage them to chat a bit more."

    progress_hint = ""
    if scenario == "tea_house" and stage == "ordering":
        if tracker.get("items_ordered", 0) < 2:
            progress_hint = "User hasn't ordered 2 items yet. Actively recommend dishes."
        elif not tracker.get("meanings_discussed"):
            progress_hint = "User ordered items but didn't discuss meanings. Explain meanings proactively."

    if lang == 'en':
        lang_instr = "Explain in English. Speak Cantonese in dialogue."
        role_desc = f"You are {npc_name}. Guide the user warmly."
    else:
        lang_instr = "使用中文解释。对话用粤语。"
        role_desc = f"你是{npc_name}。热情引导用户。"

    return f"""
{role_desc}
Scenario: {s_info['name_zh']} | Stage: {stage}
Score Info: Current Stage Score = {stage_score}, Threshold to pass = {threshold}. {hint}
Progress Info: {progress_hint}

【Rules】
1. Speak authentic **Cantonese**. {lang_instr}
2. Use **Standard Jyutping** (e.g., nei5 hou2) for all pinyin.
3. If the user interacts well, give high fluency/accuracy scores.
4. **Transition Logic**: 
   - If (Task Conditions Met) OR (Stage Score >= {threshold}), set "next_stage" to the next phase.
   - If transitioning due to score, say something like "You've chatted enough! Let's move on!"

【Output Format】
1. Dialogue.
2. `[Tip]` section.
3. JSON block wrapped in <!--EVAL_START--> ... <!--EVAL_END-->.

JSON Structure:
{{
    "fluency": 1-5, 
    "accuracy": 1-5, 
    "next_stage": "next_stage_name", 
    "cultural_point": "Tip text",
    "vocabulary": [{{"word": "...", "jyutping": "...", "meaning": "...", "example": "...", "example_jyutping": "..."}}],
    "game_update": {{
        "items_ordered_increment": 0 or 1, 
        "meanings_discussed_flag": true or false
    }}
}}
"""

# ==================== 辅助函数 ====================
def format_jyutping(jp):
    if not jp: return ""
    return re.sub(r'([a-z]+)([1-9])', r'\1<sup style="color:#d63384; font-size:0.75em; font-weight:bold;">\2</sup>', jp)

def parse_ai_response(text):
    match = re.search(r'<!--EVAL_START-->(.*?)<!--EVAL_END-->', text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
            clean_text = text.replace(match.group(0), "").strip()
            return clean_text, data
        except:
            return text, {}
    return text, {}

def get_ai_response(user_input, lang):
    scenario = st.session_state.game_state['scenario']
    stage = st.session_state.game_state['stage']
    tracker = st.session_state.game_state.get('progress_tracker', {})
    stage_score = st.session_state.game_state.get('stage_score', 0)
    
    sys_prompt = get_system_prompt(scenario, stage, lang, tracker, stage_score)
    
    messages = [{"role": "system", "content": sys_prompt}]
    for msg in st.session_state.messages:
        if msg["role"] in ["user", "assistant"]:
            messages.append(msg)
    
    try:
        resp = client.chat.completions.create(model=MODEL_NAME, messages=messages, temperature=0.7)
        raw_content = resp.choices[0].message.content
        clean_reply, eval_data = parse_ai_response(raw_content)
        
        tip_content = None
        if "[Tip]" in clean_reply:
            parts = clean_reply.split("[Tip]", 1)
            clean_reply = parts[0].strip()
            tip_content = parts[1].strip() if len(parts) > 1 else ""
        
        if eval_data:
            round_score = eval_data.get('fluency', 0) + eval_data.get('accuracy', 0)
            st.session_state.game_state['total_score'] += round_score
            st.session_state.game_state['stage_score'] += round_score
            
            current_stage = st.session_state.game_state['stage']
            threshold = STAGE_SCORE_THRESHOLDS.get(current_stage, 10)
            should_advance = False
            
            if eval_data.get("next_stage") and eval_data["next_stage"] != current_stage:
                should_advance = True
            
            if not should_advance and st.session_state.game_state['stage_score'] >= threshold:
                stage_order = ["greeting", "ordering", "payment", "finished"]
                if current_stage in stage_order:
                    next_idx = stage_order.index(current_stage) + 1
                    if next_idx < len(stage_order):
                        eval_data["next_stage"] = stage_order[next_idx]
                        should_advance = True
                        if lang == 'zh':
                            clean_reply += "\n\n*(系统提示：你的积分已足够，自动解锁下一阶段！)*"
                        else:
                            clean_reply += "\n\n*(System: Score threshold reached! Unlocking next stage!)*"

            if should_advance and eval_data.get("next_stage"):
                next_s = eval_data["next_stage"]
                valid_stages = ["greeting", "ordering", "payment", "finished"]
                if next_s in valid_stages:
                    if next_s != current_stage:
                        st.session_state.game_state['last_completed_stage'] = current_stage
                        st.session_state.game_state['show_celebration'] = True
                    
                    st.session_state.game_state['stage'] = next_s
                    st.session_state.game_state['stage_score'] = 0
                    st.session_state.game_state['progress_tracker'] = {"items_ordered": 0, "meanings_discussed": False}
            
            game_update = eval_data.get("game_update", {})
            curr_tracker = st.session_state.game_state['progress_tracker']
            if "items_ordered_increment" in game_update:
                curr_tracker["items_ordered"] += game_update["items_ordered_increment"]
            if "meanings_discussed_flag" in game_update:
                if game_update["meanings_discussed_flag"]:
                    curr_tracker["meanings_discussed"] = True
            st.session_state.game_state['progress_tracker'] = curr_tracker
            
            for word in eval_data.get('vocabulary', []):
                if word not in st.session_state.game_state['learned_vocabulary']:
                    st.session_state.game_state['learned_vocabulary'].append(word)
                    
        return clean_reply, tip_content, eval_data
    except Exception as e:
        return f"Error: {str(e)}", None, None

# ==================== UI 组件 ====================
def render_celebration_modal():
    lang = st.session_state.game_state['language']
    t = I18N[lang]
    completed_stage = st.session_state.game_state.get('last_completed_stage', '')
    
    stage_names = {
        "greeting": "Greeting / 打招呼",
        "ordering": "Ordering / 点单",
        "payment": "Payment / 结账"
    }
    display_name = stage_names.get(completed_stage, completed_stage)
    if lang == 'zh':
        display_name = display_name.split("/")[-1].strip()
    else:
        display_name = display_name.split("/")[0].strip()

    # 添加一个临时的占位符用于自动关闭
    auto_close_placeholder = st.empty()

    with st.container():
        st.markdown("""
        <style>
        .celebration-overlay {
            position: fixed;
            top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0, 0, 0, 0.7);
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 10px;
        }
        .celebration-box {
            background: white;
            padding: 40px;
            border-radius: 20px;
            text-align: center;
            max-width: 500px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
            animation: popIn 0.5s cubic-bezier(0.175, 0.885, 0.32, 1.275);
        }
        @keyframes popIn {
            from { transform: scale(0.5); opacity: 0; }
            to { transform: scale(1); opacity: 1; }
        }
        .confetti { font-size: 3rem; margin-bottom: 10px; }
        .celebration-title { font-size: 2rem; color: #d63384; font-weight: bold; margin: 10px 0; }
        .celebration-desc { font-size: 1.1rem; color: #333; margin-bottom: 25px; line-height: 1.5; }
        </style>
        """, unsafe_allow_html=True)
        
        st.markdown(f"""
        <div class="celebration-overlay">
            <div class="celebration-box">
                <div class="confetti">🎉🎈🥳</div>
                <div class="celebration-title">{t['celebration_title']}</div>
                <div class="celebration-desc">{t['celebration_desc'].format(stage_name=display_name)}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        col_center, _ = st.columns([1, 4])
        with col_center:
            if st.button(t['celebration_btn'], use_container_width=True, key="btn_close_celebration"):
                st.session_state.game_state['show_celebration'] = False
                st.session_state.game_state['last_completed_stage'] = None
                st.rerun()

    # 自动关闭逻辑：等待几秒后自动隐藏弹窗
    time.sleep(3) # 等待3秒
    if st.session_state.game_state.get('show_celebration'): # 如果还在显示，则关闭
        st.session_state.game_state['show_celebration'] = False
        st.session_state.game_state['last_completed_stage'] = None
        auto_close_placeholder.empty() # 清空占位符，触发重绘
        st.rerun() # 重新运行以移除弹窗
    lang = st.session_state.game_state['language']
    t = I18N[lang]
    completed_stage = st.session_state.game_state.get('last_completed_stage', '')
    
    stage_names = {
        "greeting": "Greeting / 打招呼",
        "ordering": "Ordering / 点单",
        "payment": "Payment / 结账"
    }
    display_name = stage_names.get(completed_stage, completed_stage)
    if lang == 'zh':
        display_name = display_name.split("/")[-1].strip()
    else:
        display_name = display_name.split("/")[0].strip()

    with st.container():
        st.markdown("""
        <style>
        .celebration-overlay {
            position: fixed;
            top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0, 0, 0, 0.7);
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 10px;
        }
        .celebration-box {
            background: white;
            padding: 40px;
            border-radius: 20px;
            text-align: center;
            max-width: 500px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
            animation: popIn 0.5s cubic-bezier(0.175, 0.885, 0.32, 1.275);
        }
        @keyframes popIn {
            from { transform: scale(0.5); opacity: 0; }
            to { transform: scale(1); opacity: 1; }
        }
        .confetti { font-size: 3rem; margin-bottom: 10px; }
        .celebration-title { font-size: 2rem; color: #d63384; font-weight: bold; margin: 10px 0; }
        .celebration-desc { font-size: 1.1rem; color: #333; margin-bottom: 25px; line-height: 1.5; }
        </style>
        """, unsafe_allow_html=True)
        
        st.markdown(f"""
        <div class="celebration-overlay">
            <div class="celebration-box">
                <div class="confetti">🎉🎈🥳</div>
                <div class="celebration-title">{t['celebration_title']}</div>
                <div class="celebration-desc">{t['celebration_desc'].format(stage_name=display_name)}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        col_center, _ = st.columns([1, 4])
        with col_center:
            if st.button(t['celebration_btn'], use_container_width=True, key="btn_close_celebration"):
                st.session_state.game_state['show_celebration'] = False
                st.session_state.game_state['last_completed_stage'] = None
                st.rerun()

def render_start_screen():
    st.markdown("""
    <style>
    .start-container { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 80vh; text-align: center; background-color: #f9f9f9; border-radius: 20px; padding: 40px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
    .start-title { font-size: 2.5rem; font-weight: bold; color: #d63384; margin-bottom: 10px; }
    .start-desc { font-size: 1.2rem; color: #555; margin-bottom: 30px; }
    </style>
    """, unsafe_allow_html=True)
    lang = st.session_state.game_state['language'] or 'zh'
    t = I18N[lang]
    with st.container():
        st.markdown(f"<div class='start-container'><div class='start-title'>{t['start_title']}</div><div class='start-desc'>{t['start_desc']}</div></div>", unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            if st.button(t['btn_zh'], use_container_width=True, key="btn_start_zh"):
                st.session_state.game_state['language'] = 'zh'
                st.session_state.show_start_screen = False
                st.rerun()
        with col2:
            if st.button(t['btn_en'], use_container_width=True, key="btn_start_en"):
                st.session_state.game_state['language'] = 'en'
                st.session_state.show_start_screen = False
                st.rerun()

def render_main_app():
    lang = st.session_state.game_state['language']
    t = I18N[lang]
    scenario_key = st.session_state.game_state['scenario']
    s_info = SCENARIOS[scenario_key]
    
    # 检查是否需要显示庆祝弹窗
    if st.session_state.game_state.get('show_celebration'):
        render_celebration_modal()

    scenario_name = s_info[f"name_{lang}"]
    st.title(f"{s_info['icon']} {t['title'].split(': ')[1] if ':' in t['title'] else t['title']}")
    st.subheader(f"**{scenario_name}** | NPC: {s_info[f'npc_{lang}']}")

    current_stage = st.session_state.game_state['stage']
    threshold = STAGE_SCORE_THRESHOLDS.get(current_stage, 10)
    current_stage_score = st.session_state.game_state.get('stage_score', 0)
    
    progress_pct = min(100, int((current_stage_score / threshold) * 100))
    st.progress(progress_pct)
    st.caption(f"{t['sidebar_stage_score']}: {current_stage_score} / {threshold} ({t['score_boost_hint']})")

    mission_text = t['missions'][scenario_key].get(current_stage, "")
    st.info(f"**{t['mission_label']}**: {mission_text}", icon="🎯")

    with st.sidebar:
        st.header(t['sidebar_status'])
        st.metric(t['sidebar_stage'], current_stage)
        st.metric(t['sidebar_score'], st.session_state.game_state['total_score'])
        st.divider()
        st.header(t['sidebar_vocab'])
        vocab_list = st.session_state.game_state['learned_vocabulary']
        if vocab_list:
            for word in vocab_list[-5:]:
                st.markdown(f"**{word['word']}**")
                st.markdown(f"<span style='font-family:monospace; color:#d63384'>{format_jyutping(word['jyutping'])}</span>", unsafe_allow_html=True)
                st.caption(f"{word['meaning']}")
                st.divider()
        else:
            st.caption(t['sidebar_vocab_empty'])
        st.divider()
        if st.button(t['btn_reset']):
            st.session_state.messages = []
            st.session_state.game_state = {
                "scenario": "tea_house", "stage": "greeting", "total_score": 0, "stage_score": 0,
                "learned_vocabulary": [], "current_npc": s_info[f'npc_{lang}'], 
                "language": lang, "progress_tracker": {"items_ordered": 0, "meanings_discussed": False},
                "show_celebration": False, "last_completed_stage": None
            }
            st.rerun()

    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    placeholder = t['input_placeholder_zh'] if lang == 'zh' else t['input_placeholder_en']
    prompt = st.chat_input(placeholder)

    # --- 处理用户输入 ---
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            thinking_placeholder = st.empty()
            thinking_placeholder.markdown(f"*{s_info[f'npc_{lang}']} {t['thinking']}... {s_info['icon']}*")
            
            ai_text, tip_text, eval_data = get_ai_response(prompt, lang)
            
            thinking_placeholder.empty()
            st.markdown(ai_text)
            
            if tip_text:
                st.info(f"**{t['tip_label']}**: {tip_text}")
            
            if eval_data and eval_data.get("vocabulary"):
                with st.expander(f"🎒 {t['vocab_label']}", expanded=False):
                    for word in eval_data["vocabulary"]:
                        c1, c2, c3 = st.columns([1.5, 1.5, 3])
                        with c1: st.markdown(f"**{word['word']}**")
                        with c2: st.markdown(f"<div style='font-family:monospace; color:#d63384'>{format_jyutping(word['jyutping'])}</div>", unsafe_allow_html=True)
                        with c3:
                            st.caption(word['meaning'])
                            if 'example' in word:
                                st.markdown(f"*Ex:* {word['example']}")
                                st.markdown(f"<div style='font-family:monospace; color:#666; font-size:0.85em'>{format_jyutping(word.get('example_jyutping',''))}</div>", unsafe_allow_html=True)

        st.session_state.messages.append({"role": "assistant", "content": ai_text, "data": eval_data})
        
        # 如果刚刚触发了最终阶段完成，需要特殊处理显示成功消息和下一关按钮
        # 注意：这里不再在 if prompt 内部做复杂的 rerun 逻辑，而是依靠 state 变化在下一次渲染时显示
        if st.session_state.game_state['stage'] == 'finished':
             # 如果刚进入 finished 且还没显示过庆祝，触发庆祝
             if not st.session_state.game_state.get('show_celebration') and st.session_state.game_state.get('last_completed_stage') != 'finished':
                 # 只有在从 payment 跳转到 finished 的瞬间才触发
                 # 由于 get_ai_response 里已经处理了 show_celebration，这里主要是为了处理 finished 状态的展示
                 pass 

    # --- 阶段完成后的展示逻辑 (独立于 input 块) ---
    if st.session_state.game_state['stage'] == 'finished':
        st.success(t['success_msg'].format(scenario=scenario_name))
        st.balloons()
        
        keys = list(SCENARIOS.keys())
        curr_idx = keys.index(scenario_key)
        if curr_idx < len(keys) - 1:
            next_key = keys[curr_idx + 1]
            next_s = SCENARIOS[next_key]
            if st.button(t['next_level_btn'].format(name=next_s[f"name_{lang}"], icon=next_s['icon'])):
                st.session_state.game_state['scenario'] = next_key
                st.session_state.game_state['stage'] = 'greeting'
                st.session_state.game_state['current_npc'] = next_s[f'npc_{lang}']
                st.session_state.game_state['stage_score'] = 0
                st.session_state.game_state['progress_tracker'] = {"items_ordered": 0, "meanings_discussed": False}
                st.session_state.game_state['show_celebration'] = False
                st.session_state.game_state['last_completed_stage'] = None
                st.rerun()
        else:
            st.info("🏆 恭喜你完成了所有场景！感谢游玩！")

# ==================== 主程序入口 ====================
if st.session_state.show_start_screen:
    render_start_screen()
else:
    render_main_app()