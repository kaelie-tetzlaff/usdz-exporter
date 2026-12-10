import argparse
import os
import sys
import struct
from pygltflib import GLTF2, DATA_URI_HEADER
from pxr import Sdf, Usd, UsdShade, UsdGeom

ROOT_FORM = Sdf.Path('/root')
MESH = ROOT_FORM.AppendChild('mesh')
MATERIAL = ROOT_FORM.AppendChild('material')

UV = MATERIAL.AppendChild('st')
SHADER = MATERIAL.AppendChild('pbr')

ALBEDO = MATERIAL.AppendChild('albedo')
NORMAL = MATERIAL.AppendChild('normal')
DIFFUSE = MATERIAL.AppendChild('diffuse')
SPECULAR = MATERIAL.AppendChild('specular')
ROUGHNESS = MATERIAL.AppendChild('roughness')
OCCLUSION = MATERIAL.AppendChild('occlusion')
METALLIC = MATERIAL.AppendChild('metallic')

TEXTURE_PATH = 'textures'


def gen_uv_texture(
            stage,
            uv,
            node_path,
            resource_path):
        print(f'Binding {resource_path}...')
        uv_texture = UsdShade.Shader.Define(stage, node_path)
        uv_texture.CreateIdAttr('UsdUVTexture')
        uv_texture.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(resource_path)
        uv_texture.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(uv.ConnectableAPI(), 'result')
        return uv_texture


def gen_normal(
            stage,
            uv,
            texture_format):
        normal = gen_uv_texture(stage, uv, NORMAL, f'{TEXTURE_PATH}/normal.{texture_format}')
        normal.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('raw')
        normal.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
        normal.CreateInput('wrapS', Sdf.ValueTypeNames.Token).Set('black')
        normal.CreateInput('wrapT', Sdf.ValueTypeNames.Token).Set('clamp')
        return normal


def gen_occlusion(
            stage,
            uv,
            texture_format):
        occlusion = gen_uv_texture(stage, uv, OCCLUSION, f'{TEXTURE_PATH}/occlusion.{texture_format}')
        occlusion.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('raw')
        occlusion.CreateInput('fallback', Sdf.ValueTypeNames.Float4).Set((1, 0, 0, 1))
        occlusion.CreateOutput('r', Sdf.ValueTypeNames.Float)
        return occlusion


def gen_metallic(
            stage,
            uv,
            texture_format):
        metallic = gen_uv_texture(stage, uv, METALLIC, f'{TEXTURE_PATH}/metallic.{texture_format}')
        metallic.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('raw')
        metallic.CreateOutput('b', Sdf.ValueTypeNames.Float)
        return metallic


def gen_albedo(
            stage,
            uv,
            texture_format):
        albedo = gen_uv_texture(stage, uv, ALBEDO, f'{TEXTURE_PATH}/albedo.{texture_format}')
        albedo.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
        return albedo


def gen_diffuse(
            stage,
            uv,
            texture_format):
        diffuse = gen_uv_texture(stage, uv, DIFFUSE, f'{TEXTURE_PATH}/diffuse.{texture_format}')
        diffuse.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
        return diffuse


def gen_specular(
            stage,
            uv,
            texture_format):
        specular = gen_uv_texture(stage, uv, SPECULAR, f'{TEXTURE_PATH}/specular.{texture_format}')
        specular.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
        return specular


def gen_roughness(
            stage,
            uv,
            texture_format):
        roughness = gen_uv_texture(stage, uv, ROUGHNESS, f'{TEXTURE_PATH}/roughness.{texture_format}')
        roughness.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('raw')
        roughness.CreateOutput('r', Sdf.ValueTypeNames.Float)
        return roughness


def gen_uv(
            stage,
            material):
        print('Unwraping UV...')
        uv = UsdShade.Shader.Define(stage, UV)
        uv.CreateIdAttr('UsdPrimvarReader_float2')
        uv.CreateInput('varname', Sdf.ValueTypeNames.Token).ConnectToSource(material.GetInput('frame:stPrimvarName'))
        uv.CreateOutput('result', Sdf.ValueTypeNames.Float2)
        return uv


def gen_output_metallic(
            stage,
            normal,
            albedo,
            occlusion,
            roughness,
            metallic):
        print('Generating PBR output shader...')
        output = UsdShade.Shader.Define(stage, SHADER)
        output.CreateIdAttr('UsdPreviewSurface')
        output.CreateInput('useSpecularWorkflow', Sdf.ValueTypeNames.Int).Set(0)
        output.CreateInput('normal', Sdf.ValueTypeNames.Normal3f).ConnectToSource(normal.ConnectableAPI(), 'rgb')
        if occlusion:
            output.CreateInput('occlusion', Sdf.ValueTypeNames.Float).ConnectToSource(occlusion.ConnectableAPI(), 'r')
        output.CreateInput('roughness', Sdf.ValueTypeNames.Float).ConnectToSource(roughness.ConnectableAPI(), 'g')
        output.CreateInput('metallic', Sdf.ValueTypeNames.Float).ConnectToSource(metallic.ConnectableAPI(), 'b')
        output.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(albedo.ConnectableAPI(), 'rgb')
        return output


def gen_output_specular(
            stage,
            normal,
            diffuse,
            specular,
            roughness,
            occlusion=None):
        print('Generating PBR output shader...')
        output = UsdShade.Shader.Define(stage, SHADER)
        output.CreateIdAttr('UsdPreviewSurface')
        output.CreateInput('useSpecularWorkflow', Sdf.ValueTypeNames.Int).Set(1)
        output.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(0)
        output.CreateInput('normal', Sdf.ValueTypeNames.Normal3f).ConnectToSource(normal.ConnectableAPI(), 'rgb')
        output.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(diffuse.ConnectableAPI(), 'rgb')
        output.CreateInput('specularColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(specular.ConnectableAPI(),
                                                                                        'rgb')
        output.CreateInput('roughness', Sdf.ValueTypeNames.Float).ConnectToSource(roughness.ConnectableAPI(), 'r')
        if occlusion:
            output.CreateInput('occlusion', Sdf.ValueTypeNames.Float).ConnectToSource(occlusion.ConnectableAPI(), 'r')
        return output


def gen_material(
            stage,
            texture_format,
            metallic,
            occlusion_path=None):
        print('Generating material...')
        material = UsdShade.Material.Define(stage, MATERIAL)
        material.CreateInput('frame:stPrimvarName', Sdf.ValueTypeNames.Token).Set('st')
        material.CreateInput('frame:tangentsPrimvarName', Sdf.ValueTypeNames.Token).Set('tangents')
        material.CreateInput('ior', Sdf.ValueTypeNames.Float).Set(1.5)

        # Find and attach our UV map to our shader
        uv = gen_uv(stage, material)

        # Create our texture shaders
        normal = gen_normal(stage, uv, texture_format)
        occlusion = None
        if occlusion_path and os.path.isfile(occlusion_path):
                occlusion = gen_occlusion(stage, uv, texture_format)

        if metallic:
                albedo = gen_albedo(stage, uv, texture_format)
                roughness = gen_roughness(stage, uv, texture_format)
                metallic = gen_metallic(stage, uv, texture_format)

                # Attach our material inputs to a new output shader
                output = gen_output_metallic(stage, normal, albedo, occlusion, roughness, metallic)
        else:
                diffuse = gen_diffuse(stage, uv, texture_format)
                specular = gen_specular(stage, uv, texture_format)
                roughness = gen_roughness(stage, uv, texture_format)

                # Attach our material inputs to a new output shader
                output = gen_output_specular(stage, normal, diffuse, specular, roughness, occlusion)

        output.CreateInput('ior', Sdf.ValueTypeNames.Float).ConnectToSource(material.GetInput('ior'))

        # Bind our output shader to the surface material
        material.CreateSurfaceOutput().ConnectToSource(output.ConnectableAPI(), 'surface')
        material.CreateDisplacementOutput().ConnectToSource(output.ConnectableAPI(), 'displacement')
        return material


def read_attribute(gltf, accessor_index, component_count):
    """Read a float attribute honoring bufferView byteStride."""
    accessor = gltf.accessors[accessor_index]
    bufferView = gltf.bufferViews[accessor.bufferView]
    buffer = gltf.buffers[bufferView.buffer]
    data = gltf.get_data_from_buffer_uri(buffer.uri)

    elem_size = component_count * 4
    stride = bufferView.byteStride or elem_size
    fmt = '<' + 'f' * component_count

    values = []
    for i in range(accessor.count):
        index = bufferView.byteOffset + accessor.byteOffset + i * stride
        values.append(struct.unpack(fmt, data[index:index + elem_size]))
    return values


def read_indices(gltf, accessor_index):
    """Read scalar index data honoring bufferView byteStride."""
    accessor = gltf.accessors[accessor_index]
    bufferView = gltf.bufferViews[accessor.bufferView]
    buffer = gltf.buffers[bufferView.buffer]
    data = gltf.get_data_from_buffer_uri(buffer.uri)

    comp_type = accessor.componentType
    type_map = {
        5121: ('<B', 1),  # UNSIGNED_BYTE
        5123: ('<H', 2),  # UNSIGNED_SHORT
        5125: ('<I', 4),  # UNSIGNED_INT
    }
    fmt, comp_size = type_map[comp_type]
    stride = bufferView.byteStride or comp_size

    return [struct.unpack(fmt, data[
        bufferView.byteOffset + accessor.byteOffset + i * stride:
        bufferView.byteOffset + accessor.byteOffset + i * stride + comp_size
    ])[0] for i in range(accessor.count)]


def gen_model(stage, model_path):
        print('Generating model...')
        xform = UsdGeom.Xform.Define(stage, ROOT_FORM)
        mesh = UsdGeom.Mesh.Define(stage, MESH)

        print('Defining model metadata...')
        stage.SetDefaultPrim(xform.GetPrim())
        stage.SetMetadata('metersPerUnit', 1)
        stage.SetMetadata('upAxis', 'Y')

        gltf = GLTF2.load_binary(model_path)

        # Because for *SOME* reason, pygltflib hardcodes the header, when this split would be simpler
        # Maybe I'll make a PR on their repo later
        for buffer in gltf.buffers:
                buffer.uri = f"{DATA_URI_HEADER}{buffer.uri.split(';base64,')[1]}"

        # There should only ever be one mesh and one primitive
        primitive = gltf.meshes[0].primitives[0]

        # Get point and face data
        print('Translating position and face data...')
        pos_accessor = gltf.accessors[primitive.attributes.POSITION]
        vertices = read_attribute(gltf, primitive.attributes.POSITION, 3)

        # Bind points to USD mesh
        mesh.GetPointsAttr().Set(vertices)
        mesh.GetExtentAttr().Set((pos_accessor.min, pos_accessor.max))
        if primitive.indices is not None:
                indices = read_indices(gltf, primitive.indices)
        else:
                indices = list(range(len(vertices)))
        mesh.GetFaceVertexIndicesAttr().Set(indices)
        mesh.GetFaceVertexCountsAttr().Set([3] * (len(indices) // 3))

        # Get normal data
        print('Translating normal data...')
        normals = read_attribute(gltf, primitive.attributes.NORMAL, 3)

        # Bind normals to USD mesh, expanded through indices to face-vertex order
        mesh.GetNormalsAttr().Set([normals[i] for i in indices])
        mesh.SetNormalsInterpolation(UsdGeom.Tokens.faceVarying)

        # Get UV data
        print('Translating UV data...')
        uv_accessor = gltf.accessors[primitive.attributes.TEXCOORD_0]
        uv = [(x, 1 - y) for x, y in read_attribute(gltf, primitive.attributes.TEXCOORD_0, 2)]

        # Bind UV to ST in USD mesh
        st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
                'st',
                Sdf.ValueTypeNames.TexCoord2fArray,
                UsdGeom.Tokens.faceVarying
        )
        st.Set(uv)
        st.SetIndices(indices)

        # Get tangent data
        print('Translating tangent data...')
        tangent_accessor = gltf.accessors[primitive.attributes.TANGENT]
        tangent = read_attribute(gltf, primitive.attributes.TANGENT, 4)

        # Bind UV to ST in USD mesh
        tangents = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
                'tangents',
                Sdf.ValueTypeNames.Float4Array,
                UsdGeom.Tokens.vertex
        )
        tangents.Set(tangent)
        tangents.SetIndices(range(tangent_accessor.count))

        print('Applying miscellaneous attributes...')
        mesh.GetSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
        return mesh


def export_metallic(
            base_name,
            texture_format,
            normal_path,
            albedo_path,
            occlusion_path,
            roughness_path,
            metallic_path):
        print('Compressing usdz archive...')
        # Create a writer for the target usdz file
        writer = Sdf.ZipFileWriter.CreateNew(f'{base_name}.usdz')

        # Add files to the archive
        writer.AddFile(f'{base_name}.usda', 'model.usda')
        writer.AddFile(normal_path, f'textures/normal.{texture_format}')
        writer.AddFile(albedo_path, f'textures/albedo.{texture_format}')
        if occlusion_path and os.path.isfile(occlusion_path):
                writer.AddFile(occlusion_path, f'textures/occlusion.{texture_format}')
        writer.AddFile(roughness_path, f'textures/roughness.{texture_format}')
        writer.AddFile(metallic_path, f'textures/metallic.{texture_format}')

        # Finalize the file
        writer.Save()
        pass


def export_specular(
            base_name,
            texture_format,
            normal_path,
            diffuse_path,
            specular_path,
            roughness_path,
            occlusion_path):
        print('Compressing usdz archive...')
        # Create a writer for the target usdz file
        writer = Sdf.ZipFileWriter.CreateNew(f'{base_name}.usdz')

        # Add files to the archive
        writer.AddFile(f'{base_name}.usda', 'model.usda')
        writer.AddFile(normal_path, f'textures/normal.{texture_format}')
        writer.AddFile(diffuse_path, f'textures/diffuse.{texture_format}')
        writer.AddFile(specular_path, f'textures/specular.{texture_format}')
        writer.AddFile(roughness_path, f'textures/roughness.{texture_format}')
        if occlusion_path and os.path.isfile(occlusion_path):
            writer.AddFile(occlusion_path, f'textures/occlusion.{texture_format}')

        # Finalize the file
        writer.Save()
        pass


def cleanup(base_name):
        print('Removing temporary files...')
        os.remove(f'{base_name}.usda')
        pass


def parse_args():
        parser = argparse.ArgumentParser(description='Options for exporting USDZ in different ways.')
        parser.add_argument(
                '--model',
                type=str,
                help='GLTF model location',
                required=True)
        parser.add_argument(
                '--normal',
                type=str,
                help='Normal texture file location',
                required=True)
        parser.add_argument(
                '--roughness',
                type=str,
                help='Roughness texture file location',
                required=True)
        parser.add_argument(
                '--format',
                type=str,
                help='The file format of the textures',
                default="png")
        parser.add_argument(
                '--use-metallic',
                action='store_true',
                help='Use metallic workflow')
        parser.add_argument(
                '--diffuse',
                type=str,
                help='(Specular) Diffuse texture file location')
        parser.add_argument(
                '--specular',
                type=str,
                help='(Specular) Specular texture file location')
        parser.add_argument(
                '--albedo',
                type=str,
                help='(Metallic) Albedo texture file location')
        parser.add_argument(
                '--metallic',
                type=str,
                help='(Metallic) Metallic texture file location')
        parser.add_argument(
                '--occlusion',
                type=str,
                help='(Optional) Occlusion texture file location')

        return parser.parse_known_args(sys.argv)[0]


def main():
        if len(sys.argv) < 6:
                print('Invalid number of arguments.')
                sys.exit(1)

        args = parse_args()

        # Get the base name of the glb file
        base_name = args.model.rsplit('.', 1)[0]

        # Open the new usd on the stage
        stage = Usd.Stage.CreateNew(f'{base_name}.usda')

        # Generate mesh from glb
        mesh = gen_model(stage, args.model)

        # Generate our new material
        material = gen_material(stage, args.format, args.use_metallic, args.occlusion)

        # Bind the material to the mesh
        UsdShade.MaterialBindingAPI(mesh).Bind(material)

        # Write our translated vertices and material graph to the usda file
        stage.Export(f'{base_name}.usda')

        # Pack and export our model
        if args.use_metallic:
                export_metallic(base_name, args.format, args.normal, args.albedo, args.occlusion, args.roughness,
                                args.metallic)
        else:
                export_specular(base_name, args.format, args.normal, args.diffuse, args.specular, args.roughness,
                                args.occlusion)

        # Clean up no longer needed files
        cleanup(base_name)
        print('Finished!')
        sys.exit(0)


if __name__ == '__main__':
        main()
