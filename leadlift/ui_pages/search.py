"""Unified search and saved-workspace interface."""
from __future__ import annotations
import json
import streamlit as st
from leadlift.db import get_db
from leadlift.search import unified_search
from leadlift.workspace import save_view
from leadlift.models import InquiryStatus


def render():
    st.header("Search")
    st.caption("Search inquiries, customers, notes, follow-ups and communication drafts")
    with get_db() as conn:
        views=conn.execute("SELECT view_id,name,filters_json FROM saved_views ORDER BY name LIMIT 100").fetchall()
    view_options={"Current search": None}
    view_options.update({f"{row['name']} · {row['view_id'][:6]}":row for row in views})
    selected=st.selectbox("Saved workspace",list(view_options),key="unified_saved_view")
    saved={}
    if selected!="Current search":
        try: saved=json.loads(view_options[selected]["filters_json"])
        except (ValueError,TypeError): st.error("Saved workspace is invalid")
    query=st.text_input("Search terms",value=str(saved.get("query",""))[:200],max_chars=200)
    cols=st.columns(3)
    with cols[0]: entities=st.multiselect("Record types",["inquiry","customer","note","followup","draft"],default=saved.get("entity_types",["inquiry","customer","note","followup","draft"]))
    with cols[1]: statuses=["All"]+[x.value for x in InquiryStatus]; status=st.selectbox("Inquiry status",statuses,index=statuses.index(saved["status"]) if saved.get("status") in statuses else 0)
    with cols[2]: min_priority=st.slider("Minimum inquiry priority",0.0,1.0,float(saved.get("priority_min",0.0)),0.1)
    more=st.expander("Additional filters")
    with more:
        start=st.text_input("Received from (YYYY-MM-DD)",value=str(saved.get("date_from") or ""))
        end=st.text_input("Received through (YYYY-MM-DD)",value=str(saved.get("date_to") or ""))
        assignment=st.text_input("Assigned to",value=str(saved.get("assigned_to") or ""),max_chars=120)
    if not query.strip():
        st.info("Enter a search term to start")
        return
    page_number=st.number_input("Page",min_value=1,max_value=20000,value=1,step=1)
    try:
        result=unified_search(query,entity_types=tuple(entities),status=status if status!="All" else None,
            priority_min=min_priority if min_priority else None,date_from=start or None,date_to=end or None,
            assigned_to=assignment or None,limit=50,offset=(int(page_number)-1)*50)
    except (ValueError,TypeError):
        st.error("Search filters are invalid")
        return
    st.text(f"{result['total']} matching records")
    if result["items"]:
        st.dataframe(result["items"],hide_index=True,use_container_width=True)
    else:
        st.info("No matching records")
    with st.form("save_unified_workspace"):
        name=st.text_input("Save this search as a workspace")
        if st.form_submit_button("Save workspace"):
            try:
                save_view(name,{"query":query,"entity_types":entities,"status":None if status=="All" else status,
                    "priority_min":min_priority,"date_from":start or None,"date_to":end or None,"assigned_to":assignment or None})
                st.success("Workspace saved")
            except (ValueError,TypeError): st.error("Workspace could not be saved")
