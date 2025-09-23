from dash import Dash, html, dcc
import plotly.express as px

app = Dash(__name__)

app.layout = html.Div([
    html.H1("Test Dash"),
    dcc.Graph(figure=px.bar(x=[1, 2, 3], y=[10, 30, 20]))
])

if __name__ == '__main__':
    app.run_server(debug=True)
