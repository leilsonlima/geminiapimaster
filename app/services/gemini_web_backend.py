# ==============================================================================
# Gemini API Master - Motor Web Não-Oficial (Web Client)
# ==============================================================================

import requests
import re
import json
import logging
import random
import string
import os
import time
from urllib.parse import unquote

logger = logging.getLogger(__name__)

class GeminiWebBackend:
    """
    Backend não-oficial para interagir com gemini.google.com.
    Versão 45.0 (Nuclear JSON Rescue): 
    - Inclui parser híbrido robusto.
    - Failsafe: Se o parser estrutural falhar, busca padrões JSON/Analysis via Regex no raw text.
    - Garante compatibilidade com respostas do Master API Gateway.
    """
    
    BASE_URL = "https://gemini.google.com"
    RPC_URL = "https://gemini.google.com/_/BardChatUi/data/assistant.lamda.BardFrontendService/StreamGenerate"
    UPLOAD_URL = "https://push.clients6.google.com/upload/"
    FALLBACK_BL = "boq_assistant-bard-web-server_20260120.10_p0"
    
    def __init__(self, cookies_dict):
        self.session = requests.Session()
        self.session.cookies.update(cookies_dict)
        self.TARGET_AUTHUSER = "7" 
        self.ACTIVE_AUTHUSER = "7" 
        
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Origin": "https://gemini.google.com",
            "Referer": "https://gemini.google.com/"
        })
        self.snlm0e = None
        self.bl = None 
        self.f_sid = None

    def _get_config(self):
        try:
            target_url = f"{self.BASE_URL}/app?authuser={self.TARGET_AUTHUSER}"
            logger.info(f"Handshake iniciando em: {target_url}")
            
            resp = self.session.get(target_url, timeout=20, allow_redirects=True)
            
            if resp.status_code != 200: 
                logger.error(f"Handshake Falhou: {resp.status_code}")
                return False

            final_url = resp.url
            detected_user = self.TARGET_AUTHUSER
            
            if "/u/0/" in final_url or "authuser=0" in final_url:
                detected_user = "0"
            elif f"/u/{self.TARGET_AUTHUSER}/" in final_url or f"authuser={self.TARGET_AUTHUSER}" in final_url:
                detected_user = self.TARGET_AUTHUSER
            
            if detected_user != self.TARGET_AUTHUSER:
                logger.warning(f" [SYNC] Redirecionado de {self.TARGET_AUTHUSER} para {detected_user}. Ajustando sessão.")
                self.ACTIVE_AUTHUSER = detected_user
            else:
                self.ACTIVE_AUTHUSER = self.TARGET_AUTHUSER
                
            self.session.headers["X-Goog-AuthUser"] = self.ACTIVE_AUTHUSER

            match_sn = re.search(r'"SNlM0e":"(.*?)"', resp.text)
            if match_sn: self.snlm0e = match_sn.group(1)
            else:
                match_wiz = re.search(r'"SNlM0e":"(.*?)"', resp.text)
                if match_wiz: self.snlm0e = match_wiz.group(1)

            patterns_bl = [r'"bl":"(boq_assistant-bard-web-server_[^"]+)"', r'bl=(boq_assistant-bard-web-server_[^"]+)']
            for p in patterns_bl:
                match = re.search(p, resp.text)
                if match:
                    self.bl = match.group(1)
                    break
            if not self.bl: self.bl = self.FALLBACK_BL

            match_sid = re.search(r'"FdrFJe":"(.*?)"', resp.text)
            if match_sid: self.f_sid = match_sid.group(1)

            return bool(self.snlm0e)
        except Exception as e:
            logger.error(f"Auth Exception: {e}")
            return False

    def upload_file(self, file_content: bytes, file_name: str, content_type: str = "text/plain"):
        try:
            user_to_use = self.ACTIVE_AUTHUSER
            logger.info(f"Upload start ({len(file_content)} bytes) User {user_to_use}...")
            
            headers = {
                "x-tenant-id": "bard-storage",
                "push-id": "feeds/mcudyrk2a4khkz",
                "x-client-pctx": "CgcSBWjK7pYx", 
                "x-goog-upload-command": "start",
                "x-goog-upload-header-content-length": str(len(file_content)),
                "x-goog-upload-protocol": "resumable",
                "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
                "User-Agent": self.session.headers["User-Agent"]
            }

            endpoint = f"{self.UPLOAD_URL}?authuser={user_to_use}"
            resp_start = self.session.post(endpoint, headers=headers, data="")
            
            if resp_start.status_code != 200:
                return None
            
            upload_url = resp_start.headers.get("x-goog-upload-url")
            if not upload_url: return None
            
            final_headers = headers.copy()
            final_headers["x-goog-upload-command"] = "upload, finalize"
            final_headers["x-goog-upload-offset"] = "0"
            final_headers["Content-Length"] = str(len(file_content))
            final_headers["Content-Type"] = content_type
            final_headers.pop("x-goog-upload-header-content-length", None)
            
            resp_upload = self.session.post(upload_url, headers=final_headers, data=file_content)
            
            if resp_upload.status_code == 200:
                return resp_upload.text.strip()
            
            return None

        except Exception as e:
            logger.error(f"Exceção Upload: {e}")
            return None

    def _try_parse_response(self, response_text):
        lines = response_text.split('\n')
        candidates = [] 
        new_context = {}
        
        full_text_buffer = []

        def deep_dive(data, depth=0):
            if depth > 100: return 
            
            if isinstance(data, str):
                s = data.strip()
                if len(s) > 5 and not s.startswith(")]}'"):
                     full_text_buffer.append(s)

                if (s.startswith('[') and s.endswith(']')) or (s.startswith('{') and s.endswith('}')):
                    try:
                        inner_json = json.loads(s)
                        if isinstance(inner_json, dict):
                            candidates.append(s)
                        else:
                            deep_dive(inner_json, depth + 1)
                            return 
                    except: pass

                if len(data) > 20: 
                    if "google.com/viewerng" in data or "drive.google.com" in data: return
                    if any(bad in data for bad in ["data_analysis_tool", "rc_", "c_", "r_", "u_"]): 
                        if len(data) < 100: return
                    if data.startswith('"[') or data.startswith('["'): return
                    candidates.append(data)

            elif isinstance(data, list):
                if data and all(isinstance(x, str) for x in data):
                    combined = "".join(data)
                    if len(combined) > 50:
                        deep_dive(combined, depth) 

                if len(data) >= 2 and isinstance(data[0], str) and len(data[0]) > 10:
                     if "cid" not in new_context and (data[0].startswith("c_") or len(data[0]) > 15):
                         new_context['cid'] = data[0]
                         if len(data) > 1 and isinstance(data[1], str): new_context['rid'] = data[1]
                for item in data: deep_dive(item, depth + 1)
            
            elif isinstance(data, dict):
                for v in data.values(): deep_dive(v, depth + 1)

        for line in lines:
            line = line.strip()
            if not line or line.isdigit() or line.startswith(")]}'"): continue
            try:
                chunk_json = json.loads(line)
                deep_dive(chunk_json)
            except: continue
        
        target_keys = ['"analysis"', '"action"', '"configuration"', '"bot_name"', '"reasoning"']
        structured = [c for c in candidates if any(k in c for k in target_keys)]
        
        if structured:
            structured.sort(key=len, reverse=True)
            best = structured[0].strip()
            if best.endswith('}') or best.endswith(']'):
                return best, new_context

        text_candidates = [c for c in candidates if len(c) > 50]
        full_body = "\n".join(text_candidates)
        if "FILE:" in full_body or "analysis" in full_body:
            return full_body, new_context

        if candidates:
            candidates.sort(key=len, reverse=True)
            best_candidate = candidates[0]
            
            if full_text_buffer:
                joined_buffer = "".join(full_text_buffer).strip()
                if len(joined_buffer) > len(best_candidate) and joined_buffer.startswith('{') and joined_buffer.endswith('}'):
                    return joined_buffer, new_context
            
            return best_candidate, new_context
            
        try:
            logger.info("Parser estrutural falhou. Tentando resgate via Regex...")
            regex_match = re.search(r'(\{.*(?:"analysis"|"action"|"configuration").*\})', response_text, re.DOTALL)
            if regex_match:
                potential_json = regex_match.group(1)
                try:
                    json.loads(potential_json)
                    logger.info("Resgate Regex com sucesso!")
                    return potential_json, new_context
                except:
                    if len(potential_json) > 50:
                        return potential_json, new_context
        except Exception as e:
            logger.error(f"Erro no Resgate Regex: {e}")

        return None, new_context

    def generate_content(self, prompt, model_name="gemini-1.5-pro", image_path=None, context_ids=None, image_bytes=None, file_content=None, file_name=None, file_mime="text/plain"):
        if not self.snlm0e or not self.bl:
            if not self._get_config(): return {"success": False, "error": "Auth Falhou."}

        try:
            current_user = self.ACTIVE_AUTHUSER
            attachments = []
            
            if file_content:
                if isinstance(file_content, str): file_content = file_content.encode('utf-8')
                scotty_id = self.upload_file(file_content, file_name or "context.txt", file_mime)
                if scotty_id:
                    attachments.append([[scotty_id, 1], file_name or "context.txt"])
                else:
                    return {"success": False, "error": "Falha no Upload."}

            target_rpc_url = self.RPC_URL.replace(".com/_", f".com/u/{current_user}/_")
            
            params = {
                "bl": self.bl,
                "_reqid": str(random.randint(100000, 999999)),
                "rt": "c",
                "authuser": current_user
            }
            if self.f_sid: params["f.sid"] = self.f_sid

            conversation_state = [None, None, None]
            if context_ids and isinstance(context_ids, dict) and context_ids.get('cid'):
                conversation_state = [context_ids.get('cid'), context_ids.get('rid'), context_ids.get('rcid')]

            payloads_to_try = []
            if not attachments:
                payloads_to_try.append(("UniversalEmpty", [prompt, 0, None, [], None, None, 0]))
                payloads_to_try.append(("SimpleText", [prompt]))
            else:
                payloads_to_try.append(("Universal", [prompt, 0, None, attachments, None, None, 0]))

            last_error = ""
            rpc_headers = {
                "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
                "X-Same-Domain": "1",
                "X-Goog-AuthUser": current_user,
                "Sec-Fetch-Site": "same-origin"
            }

            for name, content_struct in payloads_to_try:
                message_struct = [content_struct, None, conversation_state]
                rpc_payload = json.dumps([None, json.dumps(message_struct)])
                data = {"f.req": rpc_payload, "at": self.snlm0e}
                
                resp = self.session.post(target_rpc_url, params=params, data=data, headers=rpc_headers, timeout=400)
                resp.encoding = 'utf-8'

                if resp.status_code != 200:
                    last_error = f"HTTP {resp.status_code}"
                    continue

                final_text, new_context = self._try_parse_response(resp.text)
                
                if final_text:
                    return {
                        "success": True, 
                        "text": final_text, 
                        "usage": {"total_tokens": 0},
                        "context_ids": new_context
                    }
                else:
                    logger.info(f"Protocolo {name} vazio.")
                    last_error = "Resposta vazia"

            return {"success": False, "error": f"Erro IA: {last_error}"}

        except Exception as e:
            logger.error(f"Erro WebBackend: {str(e)}", exc_info=True)
            return {"success": False, "error": str(e)}