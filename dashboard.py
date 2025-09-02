import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import requests
import io

# Page config
st.set_page_config(
    page_title="Freight Brokerage Dashboard",
    page_icon="🚛",
    layout="wide"
)

# Title
st.title("🚛 Inbound Carrier Sales Dashboard")

# Load data function - specify call_logs sheet
@st.cache_data(ttl=60)  # Cache for 60 seconds
def load_data():
    sheet_id = "1tEuF03GkDWDtZ5OrVtbE4pYvdExGbvR1ZZXtf8zDB5M"
    # Target the call_logs sheet specifically using its GID
    csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=1399469664"
    
    try:
        response = requests.get(csv_url, verify=False)
        response.raise_for_status()
        
        df = pd.read_csv(io.StringIO(response.text))
        # Clean column names
        df.columns = df.columns.str.strip()
        return df
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return pd.DataFrame()

# Load data
df = load_data()

if not df.empty:
    # Add auto-refresh
    st.sidebar.button("🔄 Refresh Data")
    
    # Filter for valid deals (where final_price exists and > 0)
    df_deals = df[df['call_outcome'] == 'deal_agreed'].copy()
    df_deals = df_deals[df_deals['final_price'].notna() & (df_deals['final_price'] > 0)]
    
    # === KEY METRICS ROW ===
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_calls = len(df)
        st.metric("📞 Total Calls", total_calls)
    
    with col2:
        deals_agreed = len(df_deals)
        conversion_rate = (deals_agreed / total_calls * 100) if total_calls > 0 else 0
        st.metric("🤝 Deals Agreed", deals_agreed, f"{conversion_rate:.1f}%")
    
    with col3:
        total_revenue = df_deals['final_price'].sum() if len(df_deals) > 0 else 0
        st.metric("💰 Total Revenue", f"${total_revenue:,.0f}")
    
    with col4:
        avg_deal_value = df_deals['final_price'].mean() if len(df_deals) > 0 else 0
        st.metric("📊 Avg Deal Value", f"${avg_deal_value:,.0f}")
    
    # === CONVERSION FUNNEL ===
    st.subheader("🎯 Conversion Funnel")
    
    # Create funnel data
    funnel_data = {
        'Stage': ['Total Calls', 'Deals Agreed'],
        'Count': [total_calls, deals_agreed],
        'Percentage': [100, conversion_rate]
    }
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Funnel chart
        fig_funnel = go.Figure(go.Funnel(
            y = funnel_data['Stage'],
            x = funnel_data['Count'],
            text = [f"{count} ({pct:.1f}%)" for count, pct in zip(funnel_data['Count'], funnel_data['Percentage'])],
            textinfo = "text",
            marker_color = ["lightblue", "green"]
        ))
        fig_funnel.update_layout(title="Call to Deal Conversion")
        st.plotly_chart(fig_funnel, use_container_width=True)
    
    with col2:
        # Call outcomes breakdown
        if 'call_outcome' in df.columns:
            outcome_counts = df['call_outcome'].value_counts()
            fig_pie = px.pie(
                values=outcome_counts.values,
                names=outcome_counts.index,
                title="Call Outcomes Breakdown"
            )
            st.plotly_chart(fig_pie, use_container_width=True)
    
    # === NEGOTIATION ANALYSIS ===
    st.subheader("💼 Negotiation Performance")
    
    if len(df_deals) > 0 and 'original_rate' in df_deals.columns:
        # Calculate negotiation uplift
        df_deals['negotiation_uplift'] = df_deals['final_price'] - df_deals['original_rate']
        df_deals['uplift_percentage'] = (df_deals['negotiation_uplift'] / df_deals['original_rate']) * 100
        
        col1, col2 = st.columns(2)
        
        with col1:
            avg_uplift = df_deals['negotiation_uplift'].mean()
            avg_uplift_pct = df_deals['uplift_percentage'].mean()
            st.metric("📈 Avg Negotiation Uplift", f"${avg_uplift:,.0f}", f"{avg_uplift_pct:+.1f}%")
            
            # Scatter plot: Original vs Final Price
            fig_scatter = px.scatter(
                df_deals,
                x='original_rate',
                y='final_price',
                title="Original Rate vs Final Price",
                labels={'original_rate': 'Original Rate ($)', 'final_price': 'Final Price ($)'},
                hover_data=['load_id', 'negotiation_uplift']
            )
            # Add diagonal line (no change)
            min_val = min(df_deals['original_rate'].min(), df_deals['final_price'].min())
            max_val = max(df_deals['original_rate'].max(), df_deals['final_price'].max())
            fig_scatter.add_shape(
                type="line",
                line=dict(dash="dash", color="red"),
                x0=min_val, y0=min_val,
                x1=max_val, y1=max_val
            )
            st.plotly_chart(fig_scatter, use_container_width=True)
        
        with col2:
            # Uplift distribution
            fig_hist = px.histogram(
                df_deals,
                x='negotiation_uplift',
                title="Negotiation Uplift Distribution",
                labels={'negotiation_uplift': 'Price Increase ($)'},
                nbins=20
            )
            fig_hist.add_vline(x=avg_uplift, line_dash="dash", line_color="red", 
                              annotation_text=f"Avg: ${avg_uplift:,.0f}")
            st.plotly_chart(fig_hist, use_container_width=True)
    
    # === ROUTE AND EQUIPMENT ANALYSIS ===
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🗺️ Popular Routes")
        if 'origin' in df.columns and 'destination' in df.columns:
            df['route'] = df['origin'] + ' → ' + df['destination']
            route_counts = df['route'].value_counts().head(10)
            
            fig_routes = px.bar(
                x=route_counts.values,
                y=route_counts.index,
                orientation='h',
                title="Top 10 Routes by Call Volume",
                labels={'x': 'Number of Calls', 'y': 'Route'}
            )
            fig_routes.update_layout(height=400)
            st.plotly_chart(fig_routes, use_container_width=True)
    
    with col2:
        st.subheader("🚚 Equipment Demand")
        if 'equipment_type' in df.columns:
            equipment_counts = df['equipment_type'].value_counts()
            
            fig_equipment = px.bar(
                x=equipment_counts.index,
                y=equipment_counts.values,
                title="Equipment Type Demand",
                labels={'x': 'Equipment Type', 'y': 'Number of Calls'}
            )
            fig_equipment.update_layout(height=400)
            st.plotly_chart(fig_equipment, use_container_width=True)
    
    # === RECENT DEALS TABLE ===
    st.subheader("📋 Recent Successful Deals")
    if len(df_deals) > 0:
        # Select relevant columns for display
        display_cols = ['mc_number', 'load_id', 'origin', 'destination', 
                       'equipment_type', 'original_rate', 'final_price', 'negotiation_uplift']
        # Only show columns that exist
        available_cols = [col for col in display_cols if col in df_deals.columns]
        
        recent_deals = df_deals[available_cols].head(10)
        st.dataframe(recent_deals, use_container_width=True)
    else:
        st.info("No successful deals found in the data.")

else:
    st.error("No data found. Please check your Google Sheets connection and ensure you're pointing to the correct sheet.")