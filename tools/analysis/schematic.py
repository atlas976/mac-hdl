def render(flow, name):
    flow.run("dot", "-Tsvg", name + ".dot", "-o", name + ".svg")
