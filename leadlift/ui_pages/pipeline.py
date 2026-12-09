"""Pipeline overview and single-operator stage policy configuration."""
from __future__ import annotations
import streamlit as st
from leadlift.db import get_db
from leadlift.models import InquiryStatus
from leadlift.pipeline import get_pipeline,configure_pipeline


def render():
    st.header("Inquiry pipeline")
    st.caption("Stages use LEADLIFT's existing inquiry status model; stage history is retained.")
    config=get_pipeline()
    with get_db() as conn:
        counts={row["status"]:row["count"] for row in conn.execute("SELECT status,COUNT(*) count FROM inquiries GROUP BY status")}
    st.dataframe([{ "Stage":r["status"],"Inquiries":counts.get(r["status"],0),"Active":bool(r["active"]),"Order":r["position"]+1 }
        for r in config["stages"]],hide_index=True,use_container_width=True)
    st.subheader("Configure stages and transitions")
    st.caption("This installation is single-operator; configuration applies to its local workspace.")
    stage_data=[{"status":r["status"],"position":r["position"]+1,"active":bool(r["active"])} for r in config["stages"]]
    edited=st.data_editor(stage_data,hide_index=True,use_container_width=True,
        disabled=["status"],column_config={"position":st.column_config.NumberColumn("Order",min_value=1,max_value=len(stage_data),step=1),"active":st.column_config.CheckboxColumn("Available")},key="pipeline_stages_editor")
    valid_edges={(a.value,b.value) for a,targets in InquiryStatus.valid_transitions().items() for b in targets}
    edge_labels={f"{a} → {b}":(a,b) for a,b in sorted(valid_edges)}
    enabled_current={(r["from_status"],r["to_status"]) for r in config["transitions"] if r["enabled"]}
    selected=st.multiselect("Allowed stage transitions",list(edge_labels),default=[label for label,edge in edge_labels.items() if edge in enabled_current],key="pipeline_transitions_editor")
    if st.button("Save pipeline configuration"):
        try:
            order=[r["status"] for r in sorted(edited,key=lambda x:int(x["position"]))]
            active={r["status"] for r in edited if r["active"]}
            configure_pipeline(order,active,{edge_labels[label] for label in selected})
            st.success("Pipeline configuration saved and audited")
            st.rerun()
        except (ValueError,KeyError,TypeError):
            st.error("Configuration invalid: use every stage once and unique positions")
