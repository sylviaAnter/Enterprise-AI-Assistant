"""Optional Streamlit alternative; start the FastAPI server first."""
import httpx
import streamlit as st
BASE="http://127.0.0.1:8000"
st.set_page_config(page_title="Enterprise Assistant",layout="wide")
st.title("Enterprise AI Assistant")
st.caption("Arabic / English • documents + statistics")
if "token" not in st.session_state:
    with st.form("login"):
        username=st.selectbox("Account",["public","staff"])
        password=st.text_input("Password",type="password")
        if st.form_submit_button("Sign in"):
            r=httpx.post(BASE+"/api/login",json={"username":username,"password":password})
            if r.is_success: st.session_state.token=r.json()["token"]; st.session_state.results=[]; st.rerun()
            else: st.error("Invalid credentials")
    st.stop()
headers={"Authorization":"Bearer "+st.session_state.token}
if st.sidebar.button("New conversation"):
    httpx.post(BASE+"/api/reset",headers=headers)
    st.session_state.results=[]; st.rerun()
if st.sidebar.button("Sign out"):
    httpx.post(BASE+"/api/logout",headers=headers)
    st.session_state.clear(); st.rerun()
question=st.chat_input("Ask in Arabic or English")
if question:
    with st.spinner("Searching…"):
        try:
            res=httpx.post(BASE+"/api/chat",headers=headers,json={"question":question},timeout=480)
            res.raise_for_status(); st.session_state.results.append(res.json())
        except Exception as ex: st.error(str(ex))
for r in st.session_state.results:
    with st.chat_message("user"): st.text(r["question"])
    with st.chat_message("assistant"):
        st.text(r["answer"])
        if r["rows"]: st.dataframe(r["rows"],use_container_width=True)
        if r["comparisons"]: st.dataframe(r["comparisons"],use_container_width=True)
        for d in r["documents"]:
            with st.expander(f"{d['source']} – {d['document']} p. {d['page']}"): st.text(d["text"])
        for k in ["xlsx","pdf"]:
            if st.button("Prepare "+k.upper(),key=r["result_id"]+k):
                response=httpx.get(BASE+"/api/export/"+r["result_id"]+"/"+k,headers=headers,timeout=60)
                if response.is_success: st.download_button("Download "+k.upper(),response.content,"assistant_result."+k,key="download"+r["result_id"]+k)
                else: st.error("Export failed")
