"""the protobuf schemas of both games"""
import os
from google.protobuf import descriptor_pb2,descriptor_pool,message_factory
def pool(p):
    s=descriptor_pb2.FileDescriptorSet(); s.ParseFromString(open(p,'rb').read())
    P=descriptor_pool.DescriptorPool(); by={f.name:f for f in s.file}; done=set()
    from google.protobuf import timestamp_pb2,wrappers_pb2,any_pb2,duration_pb2
    W={}
    for m in (descriptor_pb2,timestamp_pb2,wrappers_pb2,any_pb2,duration_pb2):
        x=descriptor_pb2.FileDescriptorProto(); m.DESCRIPTOR.CopyToProto(x); W[x.name]=x
    def add(n):
        if n in done: return
        done.add(n); f=by.get(n) or W.get(n) or next((W[k] for k in W if n.endswith(k)),None)
        if f is None: raise Exception('missing '+n)
        g=descriptor_pb2.FileDescriptorProto(); g.CopyFrom(f); g.name=n
        for x in g.dependency: add(x)
        P.Add(g)
    for n in by: add(n)
    return P
def msg(P,n): return message_factory.GetMessageClass(P.FindMessageTypeByName(n))
S=(os.environ.get('CONVERTER_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'data'))+'/'
OLD=lambda:pool(S+'client2023.binpb')
NEW=lambda:pool(S+'modern.binpb')
