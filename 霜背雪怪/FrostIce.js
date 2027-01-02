// Exported by FrostItem.py from ItemPreview/scene.js.
const iceSurface=`
// VoxelOptics.PaneFragment uses the face normal, not a spherical rim.
// A soft sky, ground and broad light stand in for the world reflection probe.
vec4 iceFace(vec3 tint,vec3 lit,vec3 n,vec3 eye,float opacity){
  vec3 r=reflect(-eye,n);
  float sky=smoothstep(-.12,.32,r.y);
  float key=pow(max(0.,dot(r,normalize(vec3(-.49,1.,.36)))),18.);
  vec3 environment=mix(vec3(.16,.24,.31),vec3(.69,.85,1.),sky)+2.4*key;
  float fresnel=.024+.045*pow(1.-clamp(dot(eye,n),0.,1.),5.);
  vec3 linear=mix(pow(clamp(lit,0.,1.),vec3(2.2)),environment,fresnel);
  float alpha=mix(opacity,max(opacity,.85),smoothstep(.66,.88,tint.r));
  return vec4(pow(min(linear,vec3(1.)),vec3(1./2.2)),alpha);
}`;
