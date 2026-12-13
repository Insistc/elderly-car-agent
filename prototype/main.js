import {createApp} from 'vue';
import {ElButton,ElCheckbox,ElCollapse,ElCollapseItem,ElDatePicker,ElDrawer,ElForm,ElFormItem,ElIcon,ElInput,ElInputNumber,ElOption,ElSelect,ElSlider,ElSwitch,ElTable,ElTableColumn,ElTag,ElTimeline,ElTimelineItem} from 'element-plus';
import 'element-plus/dist/index.css';
import App from './App.vue';
import './experience.css';

const app=createApp(App);
for(const component of [ElButton,ElCheckbox,ElCollapse,ElCollapseItem,ElDatePicker,ElDrawer,ElForm,ElFormItem,ElIcon,ElInput,ElInputNumber,ElOption,ElSelect,ElSlider,ElSwitch,ElTable,ElTableColumn,ElTag,ElTimeline,ElTimelineItem])app.component(component.name,component);
app.mount('#app');
