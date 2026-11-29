import pandas as pd, numpy as np

FACTORY = {
 "Wonka Bar - Nutty Crunch Surprise":"Lot's O' Nuts","Wonka Bar - Fudge Mallows":"Lot's O' Nuts",
 "Wonka Bar -Scrumdiddlyumptious":"Lot's O' Nuts","Wonka Bar - Milk Chocolate":"Wicked Choccy's",
 "Wonka Bar - Triple Dazzle Caramel":"Wicked Choccy's","Laffy Taffy":"Sugar Shack","SweeTARTS":"Sugar Shack",
 "Nerds":"Sugar Shack","Fun Dip":"Sugar Shack","Fizzy Lifting Drinks":"Sugar Shack",
 "Everlasting Gobstopper":"Secret Factory","Hair Toffee":"The Other Factory","Lickable Wallpaper":"Secret Factory",
 "Wonka Gum":"Secret Factory","Kazookles":"The Other Factory"}
COORDS = {"Lot's O' Nuts":(32.881893,-111.768036),"Wicked Choccy's":(32.076176,-81.088371),
 "Sugar Shack":(48.11914,-96.18115),"Secret Factory":(41.446333,-90.565487),"The Other Factory":(35.1175,-89.971107)}

def load(path):
    df = pd.read_csv(path)
    df['Order Date']=pd.to_datetime(df['Order Date'],format='%d-%m-%Y',errors='coerce')
    df['Ship Date']=pd.to_datetime(df['Ship Date'],format='%d-%m-%Y',errors='coerce')
    df = df.dropna(subset=['Order Date','Ship Date']).copy()
    df['Raw Lead Time']=(df['Ship Date']-df['Order Date']).dt.days
    # Date repair: raw gaps cluster in ~365-day blocks tied to the Order ID year
    df['Order ID Year']=df['Order ID'].str.extract(r'^[A-Z]{2}-(\d{4})')[0].astype(int)
    # Anchor each year's offset on the modal Same Day gap (should be ~0 days)
    sd_min = df[df['Ship Mode']=='Same Day'].groupby('Order ID Year')['Raw Lead Time'].agg(lambda x:x.mode().iloc[0])
    off = df['Order ID Year'].map(sd_min)
    df['Lead Time']=df['Raw Lead Time']-off
    df = df[df['Lead Time']>=0].copy()
    for c in ['State/Province','City','Region','Ship Mode','Country/Region']:
        df[c]=df[c].astype(str).str.strip().str.title() if c!='Country/Region' else df[c].str.strip()
    df['Factory']=df['Product Name'].map(FACTORY)
    df['Route (State)']=df['Factory']+' → '+df['State/Province']
    df['Route (Region)']=df['Factory']+' → '+df['Region']
    df['Cost per Unit']=df['Cost']/df['Units']
    return df

def route_table(d, col, thr):
    g=d.groupby(col).agg(Shipments=('Row ID','count'),Avg_LT=('Lead Time','mean'),Std_LT=('Lead Time','std'),
        Median_LT=('Lead Time','median'),Delay_Pct=('Lead Time',lambda s:(s>thr).mean()*100),Sales=('Sales','sum')).reset_index()
    g['Std_LT']=g['Std_LT'].fillna(0)
    rng=g.Avg_LT.max()-g.Avg_LT.min()
    g['Efficiency']=100*(1-(g.Avg_LT-g.Avg_LT.min())/rng) if rng>0 else 100.0
    return g.sort_values('Avg_LT').reset_index(drop=True)
