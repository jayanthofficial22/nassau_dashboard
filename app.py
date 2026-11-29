import streamlit as st, pandas as pd, plotly.express as px, plotly.graph_objects as go
from prep import load, route_table, COORDS

st.set_page_config(page_title="Nassau Candy – Route Efficiency", layout="wide")
ABBR = {'Alabama':'AL','Alaska':'AK','Arizona':'AZ','Arkansas':'AR','California':'CA','Colorado':'CO','Connecticut':'CT',
'Delaware':'DE','District Of Columbia':'DC','Florida':'FL','Georgia':'GA','Hawaii':'HI','Idaho':'ID','Illinois':'IL','Indiana':'IN',
'Iowa':'IA','Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD','Massachusetts':'MA','Michigan':'MI',
'Minnesota':'MN','Mississippi':'MS','Missouri':'MO','Montana':'MT','Nebraska':'NE','Nevada':'NV','New Hampshire':'NH',
'New Jersey':'NJ','New Mexico':'NM','New York':'NY','North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK',
'Oregon':'OR','Pennsylvania':'PA','Rhode Island':'RI','South Carolina':'SC','South Dakota':'SD','Tennessee':'TN','Texas':'TX',
'Utah':'UT','Vermont':'VT','Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI','Wyoming':'WY'}

@st.cache_data
def get_data(src):
    return load(src)

st.title("🍬 Factory-to-Customer Shipping Route Efficiency")
up = st.sidebar.file_uploader("Dataset (CSV)", type="csv")
try:
    df = get_data(up if up else "Nassau_Candy_Distributor__2_.csv")
except FileNotFoundError:
    st.error("Place Nassau_Candy_Distributor__2_.csv next to app.py or upload it in the sidebar."); st.stop()

st.sidebar.header("Filters")
dmin, dmax = df['Order Date'].min().date(), df['Order Date'].max().date()
dr = st.sidebar.date_input("Order date range", (dmin, dmax), min_value=dmin, max_value=dmax)
regions = st.sidebar.multiselect("Region", sorted(df.Region.unique()), default=sorted(df.Region.unique()))
states = st.sidebar.multiselect("State / Province (optional)", sorted(df['State/Province'].unique()))
modes = st.sidebar.multiselect("Ship mode", sorted(df['Ship Mode'].unique()), default=sorted(df['Ship Mode'].unique()))
thr = st.sidebar.slider("Delay threshold (days)", 1, 10, 5, help="Shipments with lead time above this count as delayed")
min_n = st.sidebar.slider("Min. shipments per route (leaderboard)", 1, 100, 20)

d = df[df.Region.isin(regions) & df['Ship Mode'].isin(modes)]
if len(dr) == 2:
    d = d[(d['Order Date'].dt.date >= dr[0]) & (d['Order Date'].dt.date <= dr[1])]
if states: d = d[d['State/Province'].isin(states)]
if d.empty: st.warning("No shipments match the filters."); st.stop()

c = st.columns(4)
c[0].metric("Shipments", f"{len(d):,}")
c[1].metric("Avg lead time", f"{d['Lead Time'].mean():.2f} days")
c[2].metric(f"Delay frequency (>{thr}d)", f"{(d['Lead Time']>thr).mean()*100:.1f}%")
c[3].metric("Lead-time std dev", f"{d['Lead Time'].std():.2f}")
st.caption("Lead times use repaired dates: raw Ship/Order dates carry year-level offsets (see Data Notes tab). "
           "Note that ship mode drives lead time far more than geography, so compare routes within one mode where possible.")

t1, t2, t3, t4, t5 = st.tabs(["Route Overview", "Geographic Map", "Ship Mode", "Route Drill-Down", "Data Notes"])

with t1:
    lvl = st.radio("Route level", ["Factory → State", "Factory → Region"], horizontal=True)
    col = 'Route (State)' if lvl.endswith("State") else 'Route (Region)'
    rt = route_table(d, col, thr)
    rt = rt[rt.Shipments >= (min_n if col == 'Route (State)' else 1)]
    cA, cB = st.columns(2)
    show = lambda x: x.rename(columns={col:'Route','Avg_LT':'Avg days','Std_LT':'Std dev','Delay_Pct':'Delay %','Median_LT':'Median'})[['Route','Shipments','Avg days','Std dev','Delay %','Efficiency']].round(2)
    cA.subheader("Top 10 most efficient"); cA.dataframe(show(rt.head(10)), hide_index=True, width='stretch')
    cB.subheader("Bottom 10 least efficient"); cB.dataframe(show(rt.tail(10).iloc[::-1]), hide_index=True, width='stretch')
    fig = px.bar(rt.head(25).sort_values('Avg_LT', ascending=False), x='Avg_LT', y=col, orientation='h', color='Delay_Pct',
                 color_continuous_scale='RdYlGn_r', labels={'Avg_LT':'Avg lead time (days)','Delay_Pct':'Delay %'}, title="25 fastest routes")
    fig.update_layout(height=650); st.plotly_chart(fig, width='stretch')
    with st.expander("Full leaderboard"): st.dataframe(show(rt), hide_index=True, width='stretch')

with t2:
    us = d[d['Country/Region'] == 'United States']
    s = us.groupby('State/Province').agg(Shipments=('Row ID','count'), Avg=('Lead Time','mean'),
            Delay=('Lead Time', lambda x:(x>thr).mean()*100)).reset_index()
    s['Code'] = s['State/Province'].map(ABBR); s = s.dropna(subset=['Code'])
    metric = st.radio("Colour by", ["Avg lead time", "Delay %"], horizontal=True)
    y = 'Avg' if metric == "Avg lead time" else 'Delay'
    fig = px.choropleth(s, locations='Code', locationmode='USA-states', color=y, scope='usa', color_continuous_scale='RdYlGn_r',
                        hover_name='State/Province', hover_data={'Code':False,'Shipments':True,'Avg':':.2f','Delay':':.1f'})
    fx = pd.DataFrame([(k, *v) for k, v in COORDS.items()], columns=['Factory','lat','lon'])
    fig.add_trace(go.Scattergeo(lat=fx.lat, lon=fx.lon, text=fx.Factory, mode='markers+text', textposition='top center',
                                marker=dict(size=10, color='black', symbol='diamond'), name='Factories'))
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=10, b=0)); st.plotly_chart(fig, width='stretch')
    st.subheader("Bottlenecks: high volume + above-average lead time")
    s['Vol pct'] = s.Shipments.rank(pct=True)
    bn = s[(s['Vol pct'] >= .5) & (s.Avg > us['Lead Time'].mean())].sort_values('Avg', ascending=False)
    st.dataframe(bn[['State/Province','Shipments','Avg','Delay']].round(2), hide_index=True, width='stretch')
    st.caption("Region averages: " + ", ".join(f"{k} {v:.2f}d" for k, v in d.groupby('Region')['Lead Time'].mean().items()))

with t3:
    m = d.groupby('Ship Mode').agg(Shipments=('Row ID','count'), Avg=('Lead Time','mean'), Std=('Lead Time','std'),
            Delay=('Lead Time', lambda x:(x>thr).mean()*100), Sales=('Sales','mean'), Cost=('Cost','mean'), Profit=('Gross Profit','mean')).reset_index()
    cA, cB = st.columns(2)
    cA.plotly_chart(px.box(d, x='Ship Mode', y='Lead Time', color='Ship Mode', title="Lead-time distribution"), width='stretch')
    cB.plotly_chart(px.bar(m, x='Ship Mode', y='Delay', color='Ship Mode', title=f"% shipments > {thr} days"), width='stretch')
    st.dataframe(m.round(2), hide_index=True, width='stretch')
    st.info("Cost–time trade-off (descriptive): average cost, sales and gross profit per line item are almost identical across ship modes in this dataset, "
            "so faster modes are not visibly more expensive. The data has no freight charge, so the true cost of expediting cannot be measured here.")
    hm = d.pivot_table(index='Region', columns='Ship Mode', values='Lead Time', aggfunc='mean').round(2)
    st.plotly_chart(px.imshow(hm, text_auto=True, color_continuous_scale='RdYlGn_r', title="Avg lead time: region × ship mode"), width='stretch')

with t4:
    st_sel = st.selectbox("State / Province", sorted(d['State/Province'].unique()), index=sorted(d['State/Province'].unique()).index('California') if 'California' in set(d['State/Province']) else 0)
    ds = d[d['State/Province'] == st_sel]
    a, b, c3 = st.columns(3)
    a.metric("Shipments", len(ds)); b.metric("Avg lead time", f"{ds['Lead Time'].mean():.2f}d"); c3.metric("Delay %", f"{(ds['Lead Time']>thr).mean()*100:.1f}%")
    st.dataframe(route_table(ds, 'Route (State)', thr).rename(columns={'Route (State)':'Route'}).round(2), hide_index=True, width='stretch')
    mt = ds.groupby([ds['Order Date'].dt.to_period('M').astype(str), 'Ship Mode'])['Lead Time'].mean().reset_index()
    st.plotly_chart(px.line(mt, x='Order Date', y='Lead Time', color='Ship Mode', markers=True, title="Monthly avg lead time"), width='stretch')
    st.subheader("Order-level shipment timeline")
    o = ds.sort_values('Order Date').tail(200).copy()
    o['Shipped (repaired)'] = o['Order Date'] + pd.to_timedelta(o['Lead Time'], unit='D')
    o['Label'] = o['Order ID'].str[:18] + ' | ' + o['Factory']
    tl = px.timeline(o, x_start='Order Date', x_end='Shipped (repaired)', y='Label', color='Ship Mode')
    tl.update_yaxes(autorange='reversed', showticklabels=False); tl.update_layout(height=500, title="Most recent 200 orders: order → ship")
    st.plotly_chart(tl, width='stretch')
    st.dataframe(ds[['Order ID','Order Date','Ship Mode','Factory','City','Lead Time','Sales']].sort_values('Order Date', ascending=False), hide_index=True, width='stretch')

with t5:
    st.markdown("""
**Date repair.** In the supplied file, `Ship Date − Order Date` is 904–1,642 days. The gaps fall in four blocks tied to the year in each
Order ID, each separated by ~365 days, so the dates were shifted by whole-year offsets. This app subtracts a per-year offset anchored on
the modal Same Day gap, which gives 0–11 day lead times that behave sensibly by ship mode. Rows that go negative (3) are dropped.
The absolute offsets are an inference, not something the file documents, so confirm with the data owner.

**Factory assignment.** Each order line is assigned to the factory that makes its product (mapping in the project brief). A route is Factory → customer State or Region.

**Efficiency score.** Min–max normalised average lead time across the routes shown: 100 = fastest, 0 = slowest.
Because ship-mode mix differs by route, scores partly reflect mode mix rather than geography.
""")
    st.write("Cleaned rows:", len(df)); st.dataframe(df.head(50), width='stretch')
