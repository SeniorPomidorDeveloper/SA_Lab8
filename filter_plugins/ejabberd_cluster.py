import re


NODE_NAME = re.compile(r"[^\s'@]+@[^\s'@]+")


def ejabberd_cluster_nodes(output):
    nodes = set()
    for line in output.splitlines():
        name = line.partition("\t")[0].strip().strip("'")
        if NODE_NAME.fullmatch(name):
            nodes.add(name)
    return sorted(nodes)


class FilterModule:
    def filters(self):
        return {"ejabberd_cluster_nodes": ejabberd_cluster_nodes}
