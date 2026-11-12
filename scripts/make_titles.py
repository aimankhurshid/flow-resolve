"""Generates FLOW's own caption/hook title templates (Fusion .setting files). Run: python3 scripts/make_titles.py titles"""
import sys, os

POP = """		TemplateLayoutSize = BezierSpline {
			SplineColor = { Red = 146, Green = 194, Blue = 241 },
			KeyFrames = {
				[0] = { 0.75, RH = { 1.2, 1.05 }, Flags = { } },
				[3.5] = { 1.12, LH = { 2.3, 1.12 }, RH = { 5, 1.12 }, Flags = { } },
				[8] = { 1, LH = { 6.5, 1 }, Flags = { } }
			}
		},
"""

def setting(name, font, style, size, cy, fill, outline=None, thick=0.12, glow=None, pill=None, shadow=0.75):
    """fill/outline/glow/pill = (r,g,b). cy = vertical position (0 bottom, 1 top)."""
    r, g, b = fill
    el = []
    el.append("Red1 = Input { Value = %s, }, Green1 = Input { Value = %s, }, Blue1 = Input { Value = %s, }," % (r, g, b))
    if outline:
        el.append("Enabled2 = Input { Value = 1, }, ElementShape2 = Input { Value = 1, }, Thickness2 = Input { Value = %s, }, "
                  "Red2 = Input { Value = %s, }, Green2 = Input { Value = %s, }, Blue2 = Input { Value = %s, }, Softness2 = Input { Value = 1, }, Level2 = Input { Value = 0, }," % ((thick,) + outline))
    if pill:
        el.append("Enabled4 = Input { Value = 1, }, Level4 = Input { Value = 1, }, Round4 = Input { Value = 0.35, }, "
                  "Red4 = Input { Value = %s, }, Green4 = Input { Value = %s, }, Blue4 = Input { Value = %s, }, Softness4 = Input { Value = 1, }, "
                  "ExtendHorizontal4 = Input { Value = 0.45, }, ExtendVertical4 = Input { Value = 0.3, }," % pill)
    last = "Template"
    extra = ""
    if glow:
        gr, gg, gb = glow
        extra += """				Glow1 = SoftGlow {
					Inputs = {
						Threshold = Input { Value = 0.05, },
						Gain = Input { Value = 1.6, },
						XGlowSize = Input { Value = 18, },
						Red = Input { Value = %s, }, Green = Input { Value = %s, }, Blue = Input { Value = %s, },
						Input = Input { SourceOp = "Template", Source = "Output", },
					},
					ViewInfo = OperatorInfo { Pos = { 55, 50 } },
				},
""" % (gr, gg, gb)
        last = "Glow1"
    extra += """				DropShadow1 = ofx.com.blackmagicdesign.resolvefx.DropShadow {
					Inputs = {
						Source = Input { SourceOp = "%s", Source = "Output", },
						shadowStrength = Input { Value = %s, },
						shadowAngle = Input { Value = 270, },
						ShadowDistance = Input { Value = 0.004, },
						shadowBlur = Input { Value = 0.25, },
						shadowColorRed = Input { Value = 0, }, shadowColorGreen = Input { Value = 0, }, shadowColorBlue = Input { Value = 0, },
						isLegacyComp = Input { Value = 0, }, blendGroup = Input { Value = 0, }, blendIn = Input { Value = 1, }, blend = Input { Value = 0, },
						ignoreContentShape = Input { Value = 0, }, legacyIsProcessRGBOnly = Input { Value = 0, }, IsNoTemporalFramesReqd = Input { Value = 0, },
						refreshTrigger = Input { Value = 1, }, srcProcessingAlphaMode = Input { Value = 2, }, dstProcessingAlphaMode = Input { Value = 2, },
						resolvefxVersion = Input { Value = "2.0", }
					},
					ViewInfo = OperatorInfo { Pos = { 165, 16.5 } },
				},
""" % (last, shadow)
    return """{
	Tools = ordered() {
		%(grp)s = GroupOperator {
			NameSet = true,
			Inputs = ordered() {
				StyledText = InstanceInput { SourceOp = "Template", Source = "StyledText", Name = "Text", Page = "Controls", },
				Font = InstanceInput { SourceOp = "Template", Source = "Font", ControlGroup = 1, Page = "Controls", },
				Style = InstanceInput { SourceOp = "Template", Source = "Style", ControlGroup = 1, Page = "Controls", },
				Size = InstanceInput { SourceOp = "Template", Source = "Size", Page = "Controls", Default = %(size)s, },
				Center = InstanceInput { SourceOp = "Template", Source = "Center", Name = "Position", Page = "Controls", },
				Tracking = InstanceInput { SourceOp = "Template", Source = "CharacterSpacingClone", Name = "Tracking", Page = "Controls", Default = 1, },
				LineSpacing = InstanceInput { SourceOp = "Template", Source = "LineSpacingClone", Name = "Line Spacing", Page = "Controls", Default = 1, },
				Red1 = InstanceInput { SourceOp = "Template", Source = "Red1", Name = "Text Color", ControlGroup = 2, Page = "Controls", Default = %(r)s, },
				Green1 = InstanceInput { SourceOp = "Template", Source = "Green1", ControlGroup = 2, Page = "Controls", Default = %(g)s, },
				Blue1 = InstanceInput { SourceOp = "Template", Source = "Blue1", ControlGroup = 2, Page = "Controls", Default = %(b)s, },
			},
			Outputs = { MainOutput1 = InstanceOutput { SourceOp = "DropShadow1", Source = "Output", } },
			ViewInfo = GroupInfo { Pos = { 0, 0 } },
			Tools = ordered() {
				Template = TextPlus {
					Inputs = {
						GlobalOut = Input { Value = 299, },
						Width = Input { Value = 1080, },
						Height = Input { Value = 1920, },
						UseFrameFormatSettings = Input { Value = 1, },
						LayoutType = Input { Value = 1, },
						Wrap = Input { Value = 1, },
						LayoutSize = Input { SourceOp = "TemplateLayoutSize", Source = "Value", },
						LayoutWidth = Input { Value = 0.92, },
						LayoutHeight = Input { Value = 1, },
						Center = Input { Value = { 0.5, %(cy)s }, },
						StyledText = Input { Value = "%(sample)s", },
						Font = Input { Value = "%(font)s", },
						Style = Input { Value = "%(style)s", },
						Size = Input { Value = %(size)s, },
						CharacterSpacingClone = Input { Value = 1, },
						VerticalJustificationNew = Input { Value = 3, },
						HorizontalJustificationNew = Input { Value = 3, },
						Softness1 = Input { Value = 1, },
						%(elements)s
					},
					ViewInfo = OperatorInfo { Pos = { -55, 16.5 } },
				},
%(extra)s			},
		},
%(pop)s	},
	ActiveTool = "%(grp)s"
}
""" % dict(grp=name.replace(" ", ""), size=size, cy=cy, r=r, g=g, b=b, font=font, style=style, sample=name.split()[-1].upper(),
           elements="\n\t\t\t\t\t\t".join(el), extra=extra, pop=POP)


WHITE, BLACK, YELLOW, RED, GREEN, CYAN = (1, 1, 1), (0, 0, 0), (1, 0.84, 0.0), (1, 0.18, 0.18), (0.25, 1, 0.35), (0.2, 0.9, 1)
TEMPLATES = {
    # captions: heavy caps, black outline, sit ~68% down the frame
    "FLOW Viral White":  dict(font="Poppins", style="Black", size=0.24, cy=0.32, fill=WHITE, outline=BLACK),
    "FLOW Viral Yellow": dict(font="Poppins", style="Black", size=0.24, cy=0.32, fill=YELLOW, outline=BLACK),
    "FLOW Viral Red":    dict(font="Poppins", style="Black", size=0.24, cy=0.32, fill=RED, outline=BLACK),
    "FLOW Viral Green":  dict(font="Poppins", style="Black", size=0.24, cy=0.32, fill=GREEN, outline=BLACK),
    "FLOW Viral Glow":   dict(font="Poppins", style="ExtraBold", size=0.2, cy=0.36, fill=WHITE, glow=WHITE, shadow=0.5),
    "FLOW Viral Glow Red": dict(font="Poppins", style="ExtraBold", size=0.2, cy=0.36, fill=RED, glow=RED, shadow=0.5),
    # hooks / titles near the top
    "FLOW Hook Big":     dict(font="Poppins", style="Black", size=0.17, cy=0.70, fill=YELLOW, outline=BLACK, thick=0.14),
    "FLOW Hook Glow":    dict(font="Poppins", style="Black", size=0.17, cy=0.70, fill=YELLOW, glow=YELLOW, shadow=0.6),
    "FLOW Title Pill":   dict(font="Poppins", style="Bold", size=0.075, cy=0.865, fill=BLACK, pill=WHITE, shadow=0.35),
}

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n, kw in TEMPLATES.items():
        open(os.path.join(out, n + ".setting"), "w").write(setting(n, **kw))
    print("wrote", len(TEMPLATES))
